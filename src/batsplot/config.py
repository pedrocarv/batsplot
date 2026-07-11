"""Domain conventions and user configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import tomllib
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class SpeciesSpec:
    label: str
    mass_amu: float
    density: str
    pressure: str


@dataclass(frozen=True, slots=True)
class SectionSpec:
    coordinates: tuple[str, ...]
    labels: tuple[str, ...]
    field: tuple[str, ...] | None = None
    flip: tuple[str, ...] = ()


@dataclass(slots=True)
class Config:
    species: dict[str, SpeciesSpec] = field(default_factory=dict)
    sections: dict[str, SectionSpec] = field(default_factory=dict)
    variable_aliases: dict[str, str] = field(default_factory=dict)

    @classmethod
    def default(cls) -> "Config":
        return cls(
            species={
                "H+": SpeciesSpec("H+", 1.0, "Rho^Hp [amu/cm^3]", "P^Hp [nPa]"),
                "N+": SpeciesSpec("N+", 14.0, "Rho^Np [amu/cm^3]", "P^Np [nPa]"),
                "O+": SpeciesSpec("O+", 16.0, "Rho^Op [amu/cm^3]", "P^Op [nPa]"),
            },
            sections={
                "y=0": SectionSpec(
                    coordinates=("X [R]", "Z [R]"),
                    labels=("X [R]", "Z [R]"),
                    field=("B_x [nT]", "B_z [nT]"),
                    flip=("X [R]", "B_x [nT]"),
                ),
                "z=0": SectionSpec(
                    coordinates=("X [R]", "Y [R]"),
                    labels=("X [R]", "Y [R]"),
                    field=("B_x [nT]", "B_y [nT]"),
                    flip=("X [R]", "Y [R]", "B_x [nT]", "B_y [nT]"),
                ),
                "3d": SectionSpec(
                    coordinates=("X [R]", "Y [R]", "Z [R]"),
                    labels=("X [R]", "Y [R]", "Z [R]"),
                    field=("B_x [nT]", "B_y [nT]", "B_z [nT]"),
                ),
            },
            variable_aliases={
                "density": "Rho [amu/cm^3]",
                "pressure": "P [nPa]",
                "velocity.x": "U_x [km/s]",
                "velocity.y": "U_y [km/s]",
                "velocity.z": "U_z [km/s]",
                "magnetic_field.x": "B_x [nT]",
                "magnetic_field.y": "B_y [nT]",
                "magnetic_field.z": "B_z [nT]",
            },
        )

    @classmethod
    def from_toml(cls, path: str | Path) -> "Config":
        """Load configuration, using built-in defaults for omitted sections."""
        with Path(path).open("rb") as stream:
            raw = tomllib.load(stream)
        return cls.from_mapping(raw)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "Config":
        """Create configuration from a parsed TOML/JSON-like mapping."""
        config = cls.default()
        for name, values in raw.get("species", {}).items():
            config.species[name] = SpeciesSpec(
                label=values.get("label", name),
                mass_amu=float(values["mass_amu"]),
                density=values["density"],
                pressure=values["pressure"],
            )
        for name, values in raw.get("sections", {}).items():
            field_values = values.get("field")
            config.sections[name] = SectionSpec(
                coordinates=tuple(values["coordinates"]),  # type: ignore[arg-type]
                labels=tuple(values.get("labels", values["coordinates"])),  # type: ignore[arg-type]
                field=tuple(field_values) if field_values else None,  # type: ignore[arg-type]
                flip=tuple(values.get("flip", ())),
            )
        config.variable_aliases.update(raw.get("variables", {}))
        return config

    def to_mapping(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""
        return {
            "species": {
                name: {
                    "label": spec.label,
                    "mass_amu": spec.mass_amu,
                    "density": spec.density,
                    "pressure": spec.pressure,
                }
                for name, spec in self.species.items()
            },
            "sections": {
                name: {
                    "coordinates": list(spec.coordinates),
                    "labels": list(spec.labels),
                    "field": list(spec.field) if spec.field else None,
                    "flip": list(spec.flip),
                }
                for name, spec in self.sections.items()
            },
            "variables": dict(self.variable_aliases),
        }

    def aliases(self) -> dict[str, str]:
        result = dict(self.variable_aliases)
        for name, spec in self.species.items():
            result[f"density.{name}"] = spec.density
            result[f"pressure.{name}"] = spec.pressure
        return result

    def source_name(self, name: str) -> str:
        return self.aliases().get(name, name)

    def canonical_name(self, source_name: str) -> str:
        reverse = {value: key for key, value in self.aliases().items()}
        return reverse.get(source_name, source_name)

    def section(self, name: str) -> SectionSpec:
        try:
            return self.sections[name]
        except KeyError as exc:
            raise KeyError(
                f"Unknown section {name!r}; configured sections: {', '.join(self.sections)}"
            ) from exc


def coerce_config(config: Config | str | Path | None) -> Config:
    if config is None:
        return Config.default()
    if isinstance(config, Config):
        return config
    return Config.from_toml(config)
