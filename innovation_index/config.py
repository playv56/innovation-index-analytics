"""Settings and the profile file that says whose results to show and which peers to use."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PORT = 8061
DEFAULT_RANK_THRESHOLD = 2
#: Holds all demo editions, with the year in the sheet names.
DEMO_WORKBOOK = "demo_index_data.xlsx"
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class DataFileError(ValueError):
    """A file in the data folder that people edit by hand cannot be used."""


@dataclass(frozen=True)
class Settings:
    data_dir: Path = DEFAULT_DATA_DIR
    rank_threshold: int = DEFAULT_RANK_THRESHOLD
    max_upload_mb: int = 25

    @property
    def database(self) -> Path:
        return self.data_dir / "index.db"

    @property
    def crosswalk(self) -> Path:
        return self.data_dir / "crosswalk.json"

    @property
    def profile(self) -> Path:
        return self.data_dir / "profile.json"

    @property
    def demo_workbook(self) -> Path:
        return self.data_dir / DEMO_WORKBOOK

    @property
    def demo_folder(self) -> Path:
        """A copy of the freshly built demo, so a reset does not have to build it again."""
        return self.data_dir / "demo"


@dataclass(frozen=True)
class Profile:
    """What the workbook does not say: the home economy, peer groups and unequal weights."""

    index_name: str = "Innovation index"
    home_economy: str | None = None
    peer_groups: dict[str, list[str]] = field(default_factory=dict)
    weights: dict[str, float] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> Profile:
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            weights = {code: float(weight) for code, weight in data.get("weights", {}).items()}
            if any(weight <= 0 for weight in weights.values()):
                raise ValueError("every weight must be greater than zero")
            return cls(
                index_name=data.get("index_name", cls.index_name),
                home_economy=data.get("home_economy"),
                peer_groups={n: list(m) for n, m in data.get("peer_groups", {}).items()},
                weights=weights,
            )
        except (TypeError, AttributeError, ValueError) as error:
            raise DataFileError(f"{path.name} could not be read: {error}") from error

    def save(self, path: Path) -> None:
        write_json(
            path,
            {
                "index_name": self.index_name,
                "home_economy": self.home_economy,
                "peer_groups": self.peer_groups,
                "weights": self.weights,
            },
        )


def write_json(path: Path, data: object) -> None:
    """Write through a temporary file, so a crash cannot leave a half-written file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)
