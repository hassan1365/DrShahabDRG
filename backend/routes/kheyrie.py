# backend/routes/kheyrie.py

from flask import Blueprint, request, jsonify
from database import SessionLocal, get_connection
from models.kheyrie import Kheyrie
import logging

logger = logging.getLogger(__name__)

kheyrie_bp = Blueprint('kheyrie', __name__, url_prefix='/api/kheyrie')


@kheyrie_bp.route('/types', methods=['GET'])
def get_kheyrie_types():
    """دریافت لیست انواع Kheyrie از دیتابیس"""
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_NAME = 'KheyrieTypeConfig'
        """)
        table_exists = cursor.fetchone()[0]

        if table_exists:
            cursor.execute("""
                SELECT KheyrieCode, KheyrieName, Type, IsActive
                FROM [dbo].[KheyrieTypeConfig]
                WHERE IsActive = 1
                ORDER BY KheyrieCode
            """)
            rows = cursor.fetchall()
            cursor.close()
            conn.close()

            data = []
            for row in rows:
                data.append({
                    'code': row[0],
                    'name': row[1],
                    'type': row[2],
                    'is_active': row[3]
                })
            return jsonify({'success': True, 'data': data})
        else:
            session = SessionLocal()
            kheyrie_list = session.query(Kheyrie).order_by(Kheyrie.KheyrieCode).all()
            session.close()

            data = []
            for k in kheyrie_list:
                data.append({
                    'code': k.KheyrieCode,
                    'name': k.Kheyrie,
                    'type': 'unknown',
                    'is_active': True
                })
            return jsonify({'success': True, 'data': data})

    except Exception as e:
        logger.error(f"Error in get_kheyrie_types: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@kheyrie_bp.route('/types', methods=['POST'])
def update_kheyrie_type():
    """بروزرسانی نوع یک Kheyrie"""
    try:
        data = request.json
        code = data.get('code')
        type_name = data.get('type')

        if not code or not type_name:
            return jsonify({'success': False, 'error': 'کد و نوع الزامی است'}), 400

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_NAME = 'KheyrieTypeConfig'
        """)
        table_exists = cursor.fetchone()[0]

        if not table_exists:
            cursor.execute("""
                CREATE TABLE [dbo].[KheyrieTypeConfig] (
                    [Id] INT IDENTITY(1,1) PRIMARY KEY,
                    [KheyrieCode] INT NOT NULL,
                    [KheyrieName] NVARCHAR(200) NOT NULL,
                    [Type] NVARCHAR(50) NOT NULL DEFAULT 'unknown',
                    [IsActive] BIT NOT NULL DEFAULT 1,
                    [CreatedAt] DATETIME DEFAULT GETDATE(),
                    [UpdatedAt] DATETIME DEFAULT GETDATE()
                )
            """)
            conn.commit()

        cursor.execute("""
            SELECT COUNT(*) FROM [dbo].[KheyrieTypeConfig]
            WHERE KheyrieCode = ?
        """, (code,))
        exists = cursor.fetchone()[0]

        if exists:
            cursor.execute("""
                UPDATE [dbo].[KheyrieTypeConfig]
                SET Type = ?, UpdatedAt = GETDATE()
                WHERE KheyrieCode = ?
            """, (type_name, code))
        else:
            session = SessionLocal()
            kheyrie_obj = session.query(Kheyrie).filter(
                Kheyrie.KheyrieCode == code
            ).first()
            session.close()

            name = kheyrie_obj.Kheyrie if kheyrie_obj else f'کد {code}'
            cursor.execute("""
                INSERT INTO [dbo].[KheyrieTypeConfig] (KheyrieCode, KheyrieName, Type, IsActive)
                VALUES (?, ?, ?, 1)
            """, (code, name, type_name))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({'success': True, 'message': 'نوع با موفقیت بروزرسانی شد'})

    except Exception as e:
        logger.error(f"Error in update_kheyrie_type: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@kheyrie_bp.route('/types/<int:code>', methods=['DELETE'])
def toggle_kheyrie_type(code):
    """غیرفعال/فعال کردن یک Kheyrie"""
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_NAME = 'KheyrieTypeConfig'
        """)
        table_exists = cursor.fetchone()[0]

        if not table_exists:
            cursor.execute("""
                CREATE TABLE [dbo].[KheyrieTypeConfig] (
                    [Id] INT IDENTITY(1,1) PRIMARY KEY,
                    [KheyrieCode] INT NOT NULL,
                    [KheyrieName] NVARCHAR(200) NOT NULL,
                    [Type] NVARCHAR(50) NOT NULL DEFAULT 'unknown',
                    [IsActive] BIT NOT NULL DEFAULT 1,
                    [CreatedAt] DATETIME DEFAULT GETDATE(),
                    [UpdatedAt] DATETIME DEFAULT GETDATE()
                )
            """)
            conn.commit()

        cursor.execute("""
            SELECT COUNT(*) FROM [dbo].[KheyrieTypeConfig]
            WHERE KheyrieCode = ?
        """, (code,))
        exists = cursor.fetchone()[0]

        if exists:
            cursor.execute("""
                UPDATE [dbo].[KheyrieTypeConfig]
                SET IsActive = CASE WHEN IsActive = 1 THEN 0 ELSE 1 END,
                    UpdatedAt = GETDATE()
                WHERE KheyrieCode = ?
            """, (code,))
        else:
            session = SessionLocal()
            kheyrie_obj = session.query(Kheyrie).filter(
                Kheyrie.KheyrieCode == code
            ).first()
            session.close()

            name = kheyrie_obj.Kheyrie if kheyrie_obj else f'کد {code}'
            cursor.execute("""
                INSERT INTO [dbo].[KheyrieTypeConfig] (KheyrieCode, KheyrieName, Type, IsActive)
                VALUES (?, ?, 'unknown', 0)
            """, (code, name))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({'success': True, 'message': 'وضعیت تغییر کرد'})

    except Exception as e:
        logger.error(f"Error in toggle_kheyrie_type: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500