def get_confidence(proba):
    """คืนค่าความมั่นใจ (%) ของคลาสที่ชนะ; ถ้าไม่มีค่า proba คืน 0.0"""
    if proba is None:
        return 0.0
    return float(max(proba)) * 100
