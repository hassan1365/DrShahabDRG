from .invoices import invoices_bp
from .drugs import drugs_bp
from .reports import reports_bp
from .returns import returns_bp
from .users import users_bp

# اگه users_bp رو هنوز ایجاد نکردید، این خط رو کامنت کنید:
# from .users import users_bp

__all__ = [
    'invoices_bp',
    'drugs_bp',
    'reports_bp',
    'returns_bp',
    'users_bp'  # اگه users_bp ندارید، این رو هم کامنت کنید
]