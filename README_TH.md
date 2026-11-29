# Bike Buyer Predictor

เว็บแอปพลิเคชัน Streamlit สำหรับทำนายแนวโน้มการซื้อจักรยานของลูกค้า ด้วยโมเดล K-Nearest Neighbors (`KNeighborsClassifier`) จาก `scikit-learn`

**ภาษา:** [English](README.md) | ภาษาไทย · **รายละเอียดเพิ่มเติม:** [คู่มือสถาปัตยกรรมและโมเดล](docs/architecture.md)

## ความต้องการของระบบ (Requirements)

- Python 3.12+ (ทดสอบบน Python 3.12.10)
- `streamlit` (`1.66.1`), `pandas` (`2.2.3`), `scikit-learn` (`1.9.1`) — ดูรายการใน [requirements.txt](requirements.txt)

## การติดตั้งและเตรียมสภาพแวดล้อม (Install & Setup)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## การใช้งาน (Usage)

รันแอปพลิเคชัน Streamlit จากโฟลเดอร์หลักของโปรเจกต์:

```bash
streamlit run app.py
```

เมนูด้านข้าง (Sidebar) แบ่งการทำงานเป็น 3 โหมด:
1. **โหมดผู้ใช้ (ทำนายผล)**: กรอกข้อมูลลูกค้า 11 ฟิลด์เพื่อทำนาย `Purchased Bike` (`Yes`/`No`) พร้อมบันทึกผลลง `prediction_history.csv`
2. **ประวัติการทำนาย**: ดูประวัติการทำนายย้อนหลังเรียงตาม `Timestamp` ล่าสุด หรือกดล้างประวัติใน `prediction_history.csv`
3. **โหมดแอดมิน (จัดการข้อมูล)**: ดูข้อมูลใน `bike_buyers.csv`, ทดสอบ Stratified K-Fold Cross-Validation (`K` = 2–10), ค้นหาค่า `n_neighbors` (1–30) และ `weights` ที่ดีที่สุดด้วย `GridSearchCV` รวมถึงเพิ่มหรือลบข้อมูลตาม `ID`

## การตั้งค่า (Configuration)

ค่าเริ่มต้นของพาธไฟล์และโมเดลกำหนดไว้ใน [app.py](app.py):
- `FILE_PATH`: `bike_buyers.csv` (ชุดข้อมูลสำหรับเทรนโมเดล)
- `HISTORY_PATH`: `prediction_history.csv` (ไฟล์บันทึกประวัติการทำนาย)
- โมเดล: `KNeighborsClassifier(n_neighbors=18, weights='distance')`

## การทดสอบและประเมินผล (Tests & Evaluation)

ยังไม่มีชุดทดสอบอัตโนมัติ (unit tests) ในโปรเจกต์ ผ่านการตรวจ syntax (`python -m py_compile app.py`) และทดสอบ UI ครบทั้ง 3 โหมดบน `http://localhost:8501` แล้ว ส่วนความแม่นยำวัดผลใน **โหมดแอดมิน** ผ่าน `StratifiedKFold` (5-fold: `68.76% ± 2.23%`) และ `GridSearchCV` (`K=18`, `distance`, `68.97%`)

## โครงสร้างโปรเจกต์ (Project Layout)

```text
├── app.py                     # ไฟล์หลักของแอป Streamlit และไปป์ไลน์ KNN
├── bike_buyers.csv            # ชุดข้อมูลลูกค้า (1,002 รายการ)
├── prediction_history.csv     # ไฟล์บันทึกประวัติการทำนาย
├── requirements.txt           # รายการแพ็กเกจ Python
├── README.md                  # เอกสารภาษาอังกฤษ
├── README_TH.md               # เอกสารภาษาไทย
├── llms.txt                   # ดัชนีเอกสารสำหรับ AI
└── docs/
    └── architecture.md        # รายละเอียดไปป์ไลน์ ฟีเจอร์ และโหมดการทำงาน
```

## สถานะ (Status)

คลังโค้ดแบบส่วนตัว (Private repository) ไม่มีไฟล์สัญญาอนุญาต (License) แนบไว้
