"""SRE PCA lab: PCA / reconstruction-error anomaly detection on Prometheus metrics."""

from .archetypes import (
    ArchetypeModel,
    OptionalDependencyError,
    fit_archetypes,
    freeze_archetypes,
    project_archetypes,
)
from .core import (
    PCAModel,
    boundary_status,
    choose_baseline,
    compare_pca_models,
    fit_pca,
    freeze_pca,
    inverse_from_pcs,
    load_metrics,
    preprocess,
    remove_seasonality,
    score,
)
from .diversity import diversity_summary, mechanism_bins

__all__ = [
    "ArchetypeModel",
    "OptionalDependencyError",
    "PCAModel",
    "boundary_status",
    "choose_baseline",
    "compare_pca_models",
    "fit_pca",
    "fit_archetypes",
    "freeze_pca",
    "freeze_archetypes",
    "inverse_from_pcs",
    "load_metrics",
    "preprocess",
    "project_archetypes",
    "remove_seasonality",
    "score",
    "diversity_summary",
    "mechanism_bins",
]
__version__ = "0.1.0"
