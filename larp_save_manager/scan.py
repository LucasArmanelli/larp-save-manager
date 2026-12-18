"""Varredura somente leitura de uma raiz de instalação LARP.

Este módulo apenas lista diretórios e lê metadados (nome, tipo, tamanho,
data de modificação). Não cria, altera, move nem apaga nada sob a raiz
informada.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional


# Nomes observados; a varredura não depende só deles.
ACTIVE_SAVES_DIR = "saves"
DATA_DIR = "data"

VERSION_DIR_RE = re.compile(r"^v(\d+)$", re.IGNORECASE)
CONTAINER_RE = re.compile(r"^(.+)~([0-9A-Fa-f]+)$")
LARP_NAME_RE = re.compile(r"larp", re.IGNORECASE)
VERSION_IN_NAME_RE = re.compile(r"v?\d+\.\d+", re.IGNORECASE)
MOVED_ASIDE_RE = re.compile(
    r"(saves[-_].+|.*backup.*|.*antes.*|.*restaur.*|.*old.*|.*bak.*)",
    re.IGNORECASE,
)


@dataclass
class FileEntry:
    name: str
    size: int
    mtime: Optional[datetime]


@dataclass
class ContainerInfo:
    name: str
    path: Path
    prefix: str
    hash_suffix: Optional[str]
    versions: List[int] = field(default_factory=list)
    latest_version: Optional[int] = None
    latest_path: Optional[Path] = None
    latest_mtime: Optional[datetime] = None
    latest_files: List[FileEntry] = field(default_factory=list)


@dataclass
class ConfigInfo:
    name: str
    path: Path
    containers: List[ContainerInfo] = field(default_factory=list)


@dataclass
class UserInfo:
    name: str
    path: Path
    configs: List[ConfigInfo] = field(default_factory=list)


@dataclass
class BackupSnapshot:
    name: str
    path: Path
    kind: str  # "save-backups" | "moved-aside" | "other"
    mtime: Optional[datetime] = None


@dataclass
class TitleInfo:
    title_id: str
    path: Path
    saves_path: Optional[Path]
    has_saves: bool
    users: List[UserInfo] = field(default_factory=list)
    storage_path: Optional[Path] = None
    backups: List[BackupSnapshot] = field(default_factory=list)
    extra_siblings: List[Path] = field(default_factory=list)


@dataclass
class InstallInfo:
    name: str
    path: Path
    detected_as: str
    has_data_dir: bool
    titles: List[TitleInfo] = field(default_factory=list)
    status: str = "ok"  # ok | sem pasta de saves | sem pasta data


@dataclass
class SiblingInfo:
    name: str
    path: Path
    kind: str  # "dir" | "file"


@dataclass
class ScanReport:
    root: Path
    root_is_install: bool
    installs: List[InstallInfo] = field(default_factory=list)
    siblings: List[SiblingInfo] = field(default_factory=list)
    root_files: List[str] = field(default_factory=list)


def _mtime(path: Path) -> Optional[datetime]:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def _is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _listdir(path: Path) -> List[Path]:
    """Lista filhos imediatos. Falhas de permissão viram lista vazia."""
    try:
        with os.scandir(path) as entries:
            children = [Path(entry.path) for entry in entries]
    except OSError:
        return []
    children.sort(key=lambda p: p.name.lower())
    return children


def _looks_like_version_folder(name: str) -> bool:
    return bool(LARP_NAME_RE.search(name) or VERSION_IN_NAME_RE.search(name))


def _has_data_dir(path: Path) -> bool:
    return _is_dir(path / DATA_DIR)


def _title_dirs(install: Path) -> List[Path]:
    data = install / DATA_DIR
    if not _is_dir(data):
        return []
    titles = []
    for child in _listdir(data):
        if _is_dir(child):
            titles.append(child)
    return titles


def _has_any_saves(install: Path) -> bool:
    for title in _title_dirs(install):
        if _is_dir(title / ACTIVE_SAVES_DIR):
            return True
    return False


def looks_like_install(path: Path) -> bool:
    """Instalação: tem data/<título>/saves, tem pasta data, ou o nome parece versão LARP."""
    if not _is_dir(path):
        return False
    if _has_any_saves(path):
        return True
    if _has_data_dir(path):
        return True
    if _looks_like_version_folder(path.name):
        return True
    return False


def _parse_container_name(name: str) -> tuple[str, Optional[str]]:
    match = CONTAINER_RE.match(name)
    if match:
        return match.group(1), match.group(2)
    return name, None


def _scan_latest_files(version_dir: Path) -> List[FileEntry]:
    files: List[FileEntry] = []
    for child in _listdir(version_dir):
        if _is_file(child):
            try:
                stat = child.stat()
                files.append(
                    FileEntry(
                        name=child.name,
                        size=stat.st_size,
                        mtime=datetime.fromtimestamp(stat.st_mtime),
                    )
                )
            except OSError:
                files.append(FileEntry(name=child.name, size=0, mtime=None))
        elif _is_dir(child):
            files.append(FileEntry(name=child.name + "/", size=0, mtime=_mtime(child)))
    return files


def _scan_container(path: Path) -> ContainerInfo:
    prefix, hash_suffix = _parse_container_name(path.name)
    versions: List[int] = []
    version_paths: dict[int, Path] = {}
    for child in _listdir(path):
        if not _is_dir(child):
            continue
        match = VERSION_DIR_RE.match(child.name)
        if match:
            number = int(match.group(1))
            versions.append(number)
            version_paths[number] = child
    versions.sort()
    latest = versions[-1] if versions else None
    latest_path = version_paths.get(latest) if latest is not None else None
    return ContainerInfo(
        name=path.name,
        path=path,
        prefix=prefix,
        hash_suffix=hash_suffix,
        versions=versions,
        latest_version=latest,
        latest_path=latest_path,
        latest_mtime=_mtime(latest_path) if latest_path is not None else _mtime(path),
        latest_files=_scan_latest_files(latest_path) if latest_path is not None else [],
    )


def _scan_config(path: Path) -> ConfigInfo:
    containers = [_scan_container(child) for child in _listdir(path) if _is_dir(child)]
    return ConfigInfo(name=path.name, path=path, containers=containers)


def _scan_user(path: Path) -> UserInfo:
    configs = [_scan_config(child) for child in _listdir(path) if _is_dir(child)]
    return UserInfo(name=path.name, path=path, configs=configs)


def _scan_save_backups(backups_dir: Path) -> List[BackupSnapshot]:
    snapshots: List[BackupSnapshot] = []
    for child in _listdir(backups_dir):
        if not _is_dir(child):
            continue
        saves = child / ACTIVE_SAVES_DIR
        snapshots.append(
            BackupSnapshot(
                name=child.name,
                path=saves if _is_dir(saves) else child,
                kind="save-backups",
                mtime=_mtime(child),
            )
        )
    return snapshots


def _scan_title(title_dir: Path) -> TitleInfo:
    saves_path = title_dir / ACTIVE_SAVES_DIR
    has_saves = _is_dir(saves_path)
    users: List[UserInfo] = []
    if has_saves:
        users = [_scan_user(child) for child in _listdir(saves_path) if _is_dir(child)]

    storage_path = title_dir / "storage"
    storage = storage_path if _is_dir(storage_path) else None

    backups: List[BackupSnapshot] = []
    extra: List[Path] = []
    save_backups = title_dir / "save-backups"
    if _is_dir(save_backups):
        backups.extend(_scan_save_backups(save_backups))

    for child in _listdir(title_dir):
        if not _is_dir(child):
            continue
        name = child.name
        if name in (ACTIVE_SAVES_DIR, "storage", "save-backups"):
            continue
        extra.append(child)
        if MOVED_ASIDE_RE.match(name) or name.lower().startswith("saves"):
            backups.append(
                BackupSnapshot(
                    name=name,
                    path=child,
                    kind="moved-aside",
                    mtime=_mtime(child),
                )
            )
        else:
            backups.append(
                BackupSnapshot(
                    name=name,
                    path=child,
                    kind="other",
                    mtime=_mtime(child),
                )
            )

    return TitleInfo(
        title_id=title_dir.name,
        path=title_dir,
        saves_path=saves_path if has_saves else None,
        has_saves=has_saves,
        users=users,
        storage_path=storage,
        backups=backups,
        extra_siblings=extra,
    )


def scan_install(path: Path) -> InstallInfo:
    has_data = _has_data_dir(path)
    titles = [_scan_title(title) for title in _title_dirs(path)]
    if any(title.has_saves for title in titles):
        status = "ok"
        detected = "data/<title>/saves"
    elif has_data:
        status = "sem pasta de saves"
        detected = "pasta data sem saves"
    elif _looks_like_version_folder(path.name):
        status = "sem pasta de saves"
        detected = "pasta de versão"
    else:
        status = "sem pasta de saves"
        detected = "candidato"

    return InstallInfo(
        name=path.name,
        path=path,
        detected_as=detected,
        has_data_dir=has_data,
        titles=titles,
        status=status,
    )


def scan_root(root: Path) -> ScanReport:
    root = root.expanduser()
    try:
        root = root.resolve()
    except OSError:
        pass

    if not root.exists():
        raise FileNotFoundError(f"Caminho não encontrado: {root}")
    if not _is_dir(root):
        raise NotADirectoryError(f"O caminho não é uma pasta: {root}")

    report = ScanReport(root=root, root_is_install=False)

    # A própria raiz pode ser uma instalação (o usuário passou a pasta da versão).
    if looks_like_install(root) and (
        _has_any_saves(root) or _has_data_dir(root) or _looks_like_version_folder(root.name)
    ):
        # Se a raiz parece uma coleção (vários filhos LARP), trata como raiz.
        child_installs = [
            child
            for child in _listdir(root)
            if _is_dir(child) and looks_like_install(child)
        ]
        looks_like_collection = len(child_installs) >= 1 and not _has_data_dir(root)
        if looks_like_collection:
            report.root_is_install = False
        else:
            report.root_is_install = True
            report.installs.append(scan_install(root))
            return report

    for child in _listdir(root):
        if _is_file(child):
            report.root_files.append(child.name)
            continue
        if not _is_dir(child):
            continue
        if looks_like_install(child):
            report.installs.append(scan_install(child))
        else:
            report.siblings.append(SiblingInfo(name=child.name, path=child, kind="dir"))

    return report


def format_mtime(value: Optional[datetime]) -> str:
    if value is None:
        return "?"
    return value.strftime("%Y-%m-%d %H:%M")


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.1f} MiB"


def render_report(report: ScanReport) -> str:
    lines: List[str] = []
    lines.append(f"Raiz: {report.root}")
    lines.append("Modo: somente leitura (nada é criado, alterado, movido ou apagado)")
    lines.append("")

    if report.root_files:
        lines.append("Arquivos na raiz: " + ", ".join(report.root_files))
        lines.append("")

    if report.siblings:
        names = ", ".join(item.name for item in report.siblings)
        lines.append(f"Pastas irmãs sem saves (não são instalações): {names}")
        lines.append("")

    if not report.installs:
        lines.append("Nenhuma instalação LARP detectada nesta raiz.")
        return "\n".join(lines) + "\n"

    lines.append(f"Instalações detectadas: {len(report.installs)}")
    lines.append("")

    for install in report.installs:
        lines.extend(_render_install(install))
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _render_install(install: InstallInfo) -> List[str]:
    lines = [
        f"Instalação: {install.name}",
        f"  Caminho: {install.path}",
        f"  Detectada como: {install.detected_as}",
    ]
    if install.status != "ok":
        lines.append(f"  {install.status}")
        if not install.has_data_dir:
            lines.append("  (extração nova ou ainda não executada: pasta data ausente)")
        elif not install.titles:
            lines.append("  (pasta data presente, mas nenhum título encontrado)")
        return lines

    for title in install.titles:
        lines.extend(_render_title(title))
    return lines


def _render_title(title: TitleInfo) -> List[str]:
    lines = [f"  Título: {title.title_id}"]
    if not title.has_saves:
        lines.append("    sem pasta de saves")
    else:
        lines.append(f"    Saves ativos: {title.saves_path}")
        if not title.users:
            lines.append("    (pasta de saves vazia)")
        for user in title.users:
            lines.append(f"    Usuário: {user.name}")
            if not user.configs:
                lines.append("      (nenhuma pasta de config)")
            for config in user.configs:
                lines.append(f"      Config: {config.name}")
                if not config.containers:
                    lines.append("        (nenhum contêiner)")
                for container in config.containers:
                    lines.extend(_render_container(container))

    if title.storage_path is not None:
        lines.append(f"    Storage: {title.storage_path}")

    active_backups = [b for b in title.backups if b.kind == "save-backups"]
    moved = [b for b in title.backups if b.kind == "moved-aside"]
    other = [b for b in title.backups if b.kind == "other"]

    if active_backups:
        lines.append("    Backups de importação (save-backups), não são os saves ativos:")
        for backup in active_backups:
            stamp = format_mtime(backup.mtime)
            lines.append(f"      {backup.name}  ({stamp})  {backup.path}")
    if moved:
        lines.append("    Pastas de saves afastadas, não são os saves ativos:")
        for backup in moved:
            stamp = format_mtime(backup.mtime)
            lines.append(f"      {backup.name}  ({stamp})  {backup.path}")
    if other:
        lines.append("    Outras pastas ao lado de saves:")
        for backup in other:
            lines.append(f"      {backup.name}  {backup.path}")
    return lines


def _render_container(container: ContainerInfo) -> List[str]:
    if container.latest_version is None:
        latest = "sem diretório vN"
        versions = ""
    else:
        latest = f"v{container.latest_version}"
        if container.versions:
            versions = "  versões: " + ", ".join(f"v{n}" for n in container.versions)
        else:
            versions = ""
    stamp = format_mtime(container.latest_mtime)
    lines = [
        f"        Contêiner: {container.name}",
        f"          última: {latest}  ({stamp}){versions}",
    ]
    if container.latest_path is not None:
        lines.append(f"          caminho: {container.latest_path}")
    if container.latest_files:
        lines.append("          conteúdo da última versão:")
        for entry in container.latest_files:
            if entry.name.endswith("/"):
                lines.append(f"            {entry.name}")
            else:
                lines.append(
                    f"            {entry.name}  {format_size(entry.size)}  {format_mtime(entry.mtime)}"
                )
    return lines
