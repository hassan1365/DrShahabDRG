from .invoices import invoices_bp
from .drugs import drugs_bp
from .reports import reports_bp
from .returns import returns_bp
from .product_analysis import product_analysis_bp

__all__ = [
    'invoices_bp',
    'drugs_bp',
    'reports_bp',
    'returns_bp',
    'product_analysis_bp'
]