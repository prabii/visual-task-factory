from . import bar_chart, circuit, gauge, grid_path, logic, shapes_spatial, warehouse

_MODULES = {
    "bar_chart": bar_chart,
    "grid_path": grid_path,
    "shapes_spatial": shapes_spatial,
    "warehouse": warehouse,
    "circuit": circuit,
    "gauge": gauge,
    "logic": logic,
}
REGISTRY = {k: m.generate for k, m in _MODULES.items()}
QTYPES = {k: m.QTYPES for k, m in _MODULES.items()}
RENDERERS = {k: m.render for k, m in _MODULES.items()}
QTYPES_FOR = {k: getattr(m, "QTYPES_FOR", {}) for k, m in _MODULES.items()}  # level -> question types that make sense there
