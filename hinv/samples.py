"""Sample bookkeeping: parse sample file names and provide collider-dependent settings.

File names follow the WHIZARD/ILD convention, e.g.
    E240-FCCee_PB_noISR.Pe2e2h_inv.Gwhizard-3_1_5.eU.pU.I403001.0.slcio
    E250-SetA.P4f_mumununu.Gwhizard-3_1_5.eL.pR.I403002.0_obs.npz
    E250-SetA.P2f_mumu.eL.pR.I403003  (sample directory of the WHIZARD production)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
GEOMETRY_DIR = REPO_DIR / "ild-sgv-geometries"  # git submodule

ILC = "ILC"
FCCEE = "FCC-ee"


@dataclass(frozen=True)
class Sample:
    energy: int  # nominal centre-of-mass energy [GeV]
    collider: str  # ILC or FCCEE
    isr: bool
    process: str  # e.g. e2e2h_inv
    polarisation: str | None = None  # eL.pR, eR.pL or eU.pU (unpolarised)
    process_id: int | None = None
    file_index: int | None = None

    @property
    def key(self) -> tuple:
        """Identifies the sample independent of the file, e.g. to group its files."""
        return (self.collider, self.energy, self.isr, self.process, self.polarisation)


@dataclass(frozen=True)
class ColliderSettings:
    cms_energy: float  # [GeV]
    crossing_angle: float  # half crossing angle [rad], applied by SGV to head-on events
    sgv_geometry: Path
    detector_model: str  # full-sim model for the Gaudi steering (and LCIO header)
    sgv_steering: Path | None = None  # None: $SGV_DIR/tests/sgv.steer (ILD@ILC, DBD geometry)


def parse_sample(path: str | Path) -> Sample:
    tokens = Path(path).name.split(".")
    if len(tokens) < 2 or not tokens[1].startswith("P"):
        raise ValueError(f"Cannot parse sample name: {path}")

    setup, process = tokens[0], tokens[1][1:]
    energy, machine = setup.split("-", 1)

    polarisation = process_id = file_index = None
    for i, token in enumerate(tokens[2:], start=2):
        following = tokens[i + 1] if i + 1 < len(tokens) else ""
        if token in ("eL", "eR", "eU") and following in ("pL", "pR", "pU"):
            polarisation = f"{token}.{following}"
        elif token.startswith("I") and token[1:].isdigit():
            process_id = int(token[1:])
            # the file index follows the process ID, possibly with a suffix (0_obs, ...)
            index = following.split("_")[0]
            file_index = int(index) if index.isdigit() else None

    return Sample(
        energy=int(energy.lstrip("E")),
        collider=FCCEE if machine.startswith("FCCee") else ILC,
        isr=not machine.endswith("_noISR"),
        process=process,
        polarisation=polarisation,
        process_id=process_id,
        file_index=file_index,
    )


def collider_settings(sample: Sample, ild_fcc_version: int = 1) -> ColliderSettings:
    """Settings of the collider and energy of a sample, see settings_of()."""
    return settings_of(sample.collider, sample.energy, ild_fcc_version)


def settings_of(collider: str, energy: float, ild_fcc_version: int = 1) -> ColliderSettings:
    """ILD@FCC uses the given ILD_FCCee version (1 or 2), ILD@ILC uses ILD_l5_o1_v02."""
    if collider == FCCEE:
        settings = ColliderSettings(
            cms_energy=float(energy),
            crossing_angle=0.015,  # 30 mrad full crossing angle
            sgv_geometry=GEOMETRY_DIR / f"fcc-ee/sgv_geo_ILD_FCCee_v{ild_fcc_version:02d}.inp",
            detector_model=f"ILD_FCCee_v{ild_fcc_version:02d}",
            sgv_steering=GEOMETRY_DIR / f"fcc-ee/sgv_ild_fccee_v{ild_fcc_version:02d}.steer",
        )
    else:
        settings = ColliderSettings(
            cms_energy=float(energy),
            crossing_angle=0.007,  # 14 mrad full crossing angle
            sgv_geometry=GEOMETRY_DIR / "ilc/sgv_geo_ILD_l5_v02.inp",
            detector_model="ILD_l5_o1_v02",
            sgv_steering=GEOMETRY_DIR / "ilc/sgv_ild_ilc.steer",
        )

    for f in (settings.sgv_geometry, settings.sgv_steering):
        if f is not None and not f.is_file():
            raise FileNotFoundError(
                f"SGV input not found: {f} (run `git submodule update --init` in {REPO_DIR})"
            )
    return settings
