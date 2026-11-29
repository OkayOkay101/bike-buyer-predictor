import streamlit as st
import pandas as pd
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import cross_val_score, GridSearchCV, StratifiedKFold
import os
import datetime
import time

# ----------------------------------------
# 1. การตั้งค่าหน้าเว็บ และ การระบุตำแหน่งไฟล์แบบตายตัว (Absolute Path)
# ----------------------------------------
st.set_page_config(page_title="Bike Buyer Predictor", layout="wide")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_PATH = os.path.join(BASE_DIR, 'bike_buyers.csv')
HISTORY_PATH = os.path.join(BASE_DIR, 'prediction_history.csv')

# ----------------------------------------
# 2. ฟังก์ชันโหลดข้อมูล และเทรนโมเดล
# ----------------------------------------
def get_model_and_data():
    if not os.path.exists(FILE_PATH):
        st.error(f"ไม่พบไฟล์ข้อมูล กรุณาตรวจสอบว่ามีไฟล์นี้อยู่หรือไม่:\n{FILE_PATH}")
        st.stop()
        
    df = pd.read_csv(FILE_PATH)
    
    X = df.drop(['ID', 'Purchased Bike'], axis=1, errors='ignore')
    y = df['Purchased Bike']
    
    numeric_features = ['Income', 'Children', 'Cars', 'Age']
    categorical_features = ['Marital Status', 'Gender', 'Education', 'Occupation', 'Home Owner', 'Commute Distance', 'Region']
    
    numeric_transformer = Pipeline(steps=[
        ('imputer', SimpleImputer(strategy='median')),
        ('scaler', StandardScaler())
    ])
        
    categorical_transformer = Pipeline(steps=[
        ('imputer', SimpleImputer(strategy='most_frequent')),
        ('onehot', OneHotEncoder(handle_unknown='ignore'))
    ])
        
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', numeric_transformer, numeric_features),
            ('cat', categorical_transformer, categorical_features)
        ])
            
    model = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('classifier', KNeighborsClassifier(n_neighbors=18, weights='distance'))
    ])
                    
    model.fit(X, y)
    return model, df

def save_prediction_history(input_data, prediction):
    history_df = input_data.copy()
    history_df['Predicted_Result'] = prediction
    history_df['Timestamp'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    if os.path.exists(HISTORY_PATH):
        history_df.to_csv(HISTORY_PATH, mode='a', header=False, index=False)
    else:
        history_df.to_csv(HISTORY_PATH, mode='w', header=True, index=False)

model, df = get_model_and_data()

# ----------------------------------------
# 3. เมนูนำทาง (Sidebar)
# ----------------------------------------
st.sidebar.title("เมนูหลัก")
mode = st.sidebar.radio("เลือกโหมดการทำงาน:", [
    "🚴‍♂️ โหมดผู้ใช้ (ทำนายผล)", 
    "📜 ประวัติการทำนาย", 
    "🔒 โหมดแอดมิน (จัดการข้อมูล)"
])

# ----------------------------------------
# 4. โหมดผู้ใช้ (User Mode)
# ----------------------------------------
if mode == "🚴‍♂️ โหมดผู้ใช้ (ทำนายผล)":
    st.title("ระบบทำนายการซื้อจักรยานด้วยโมเดล KNN")
    st.markdown("กรุณากรอกข้อมูลของลูกค้าด้านล่าง เพื่อทำนายว่าลูกค้ามีแนวโน้มจะซื้อจักรยานหรือไม่")
    
    if 'prediction' not in st.session_state:
        st.session_state.prediction = None
    
    col1, col2 = st.columns(2)
    with col1:
        marital = st.selectbox("สถานภาพ (Marital Status)", ["Single", "Married"])
        gender = st.selectbox("เพศ (Gender)", ["Male", "Female"])
        income = st.number_input("รายได้ (Income)", min_value=0, value=50000, step=1000)
        children = st.number_input("จำนวนบุตร (Children)", min_value=0, max_value=10, value=0)
        education = st.selectbox("ระดับการศึกษา (Education)", df['Education'].dropna().unique())
        occupation = st.selectbox("อาชีพ (Occupation)", df['Occupation'].dropna().unique())
        
    with col2:
        home_owner = st.selectbox("เป็นเจ้าของบ้าน (Home Owner)", ["Yes", "No"])
        cars = st.number_input("จำนวนรถยนต์ (Cars)", min_value=0, max_value=10, value=1)
        commute = st.selectbox("ระยะทางไปทำงาน (Commute Distance)", df['Commute Distance'].dropna().unique())
        region = st.selectbox("ภูมิภาค (Region)", df['Region'].dropna().unique())
        age = st.number_input("อายุ (Age)", min_value=18, max_value=100, value=30)
        
    if st.button("🔍 ทำนายผล", use_container_width=True, type="primary"):
        input_data = pd.DataFrame({
            'Marital Status': [marital], 'Gender': [gender], 'Income': [income],
            'Children': [children], 'Education': [education], 'Occupation': [occupation],
            'Home Owner': [home_owner], 'Cars': [cars], 'Commute Distance': [commute],
            'Region': [region], 'Age': [age]
        })
        
        prediction = model.predict(input_data)[0]
        save_prediction_history(input_data, prediction)
        
        st.session_state.prediction = prediction

    if st.session_state.prediction is not None:
        st.markdown("---")
        if st.session_state.prediction == 'Yes':
            st.success("🎉 **ผลการทำนาย:** ลูกค้ารายนี้ **มีแนวโน้มที่จะซื้อ** จักรยาน")
        else:
            st.error("❌ **ผลการทำนาย:** ลูกค้ารายนี้ **ไม่มีแนวโน้มที่จะซื้อ** จักรยาน")

# ----------------------------------------
# 5. โหมดประวัติการทำนาย (History Mode)
# ----------------------------------------
elif mode == "📜 ประวัติการทำนาย":
    st.title("ประวัติการทำนายทั้งหมด")
    
    if os.path.exists(HISTORY_PATH):
        history_df = pd.read_csv(HISTORY_PATH)
        history_df = history_df.sort_values(by='Timestamp', ascending=False).reset_index(drop=True)
        
        st.write(f"จำนวนครั้งที่มีการทำนาย: **{len(history_df)} ครั้ง**")
        st.dataframe(history_df)
        
        if st.button("🗑️ ล้างประวัติทั้งหมด"):
            os.remove(HISTORY_PATH)
            st.success("ล้างประวัติการทำนายเรียบร้อยแล้ว!")
            st.rerun()
    else:
        st.info("ยังไม่มีประวัติการทำนายในระบบ ลองไปที่โหมดผู้ใช้เพื่อทำการทดสอบทำนายดูครับ")

# ----------------------------------------
# 6. โหมดผู้ดูแลระบบ (Admin Mode)
# ----------------------------------------
elif mode == "🔒 โหมดแอดมิน (จัดการข้อมูล)":
    st.title("พื้นที่สำหรับผู้ดูแลระบบ")
    
    st.subheader("📊 ข้อมูลทั้งหมดในฐานข้อมูลสำหรับเทรน")
    st.dataframe(df)
    st.write(f"จำนวนข้อมูลทั้งหมด: **{len(df)} รายการ**")
    
    # 6.1 ประเมินประสิทธิภาพโมเดล
    st.markdown("---")
    st.subheader("🧪 ประเมินประสิทธิภาพโมเดลด้วย Stratified K-Fold Cross-Validation")
    
    cv_k = st.slider("เลือกจำนวน Folds (K):", min_value=2, max_value=10, value=5)
    if st.button("🚀 เริ่มการทดสอบ Cross-Validation"):
        with st.spinner("กำลังคำนวณ..."):
            X = df.drop(['ID', 'Purchased Bike'], axis=1, errors='ignore')
            y = df['Purchased Bike']
            
            skf = StratifiedKFold(n_splits=cv_k, shuffle=True, random_state=42)
            scores = cross_val_score(model, X, y, cv=skf, scoring='accuracy')
            
            st.success(f"ทดสอบสำเร็จด้วย Stratified {cv_k}-Fold Cross-Validation!")
            m1, m2 = st.columns(2)
            m1.metric("ค่าความแม่นยำเฉลี่ย (Mean Accuracy)", f"{scores.mean()*100:.2f}%")
            m2.metric("ค่าเบี่ยงเบนมาตรฐาน (Std Dev)", f"±{scores.std()*100:.2f}%")
            
            fold_df = pd.DataFrame({
                'Fold': [f"Fold {i+1}" for i in range(cv_k)],
                'Accuracy (%)': [f"{score*100:.2f}%" for score in scores]
            })
            st.table(fold_df)

    # 6.2 อัลกอริทึมหาค่า K ที่ดีที่สุด
    st.markdown("---")
    st.subheader("🎯 ค้นหาค่า K ที่ดีที่สุด (Hyperparameter Tuning)")
    if st.button("🔎 เริ่มค้นหาค่า K ที่ดีที่สุด", type="primary"):
        with st.spinner("กำลังค้นหา..."):
            X_tune = df.drop(['ID', 'Purchased Bike'], axis=1, errors='ignore')
            y_tune = df['Purchased Bike']
            
            tune_model = Pipeline(steps=[
                ('preprocessor', model.named_steps['preprocessor']),
                ('classifier', KNeighborsClassifier())
            ])
            
            param_grid = {
                'classifier__n_neighbors': range(1, 31),
                'classifier__weights': ['uniform', 'distance']
            }
            
            grid_search = GridSearchCV(tune_model, param_grid, cv=5, scoring='accuracy', n_jobs=-1)
            grid_search.fit(X_tune, y_tune)
            
            st.success("🎉 ค้นหาค่า K เสร็จสิ้น!")
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("✅ ค่า K ที่ดีที่สุด (Best K)", grid_search.best_params_['classifier__n_neighbors'])
            col_b.metric("⚖️ รูปแบบ Weight ที่ดีที่สุด", grid_search.best_params_['classifier__weights'])
            col_c.metric("📈 ความแม่นยำสูงสุดที่ทำได้", f"{grid_search.best_score_ * 100:.2f}%")

    # 6.3 เพิ่มข้อมูลลูกค้าใหม่
    st.markdown("---")
    st.subheader("➕ เพิ่มข้อมูลลูกค้าใหม่แบบแมนนวล")
    
    with st.form("add_data_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            new_id = st.number_input("ID ลูกค้า", min_value=df['ID'].max() + 1 if not df.empty else 1, step=1)
            new_marital = st.selectbox("Marital Status", ["Single", "Married"])
            new_gender = st.selectbox("Gender", ["Male", "Female"])
            new_income = st.number_input("Income", min_value=0, value=40000)
            new_purchased = st.selectbox("Purchased Bike (ผลลัพธ์จริง)", ["Yes", "No"])
        with c2:
            new_children = st.number_input("Children", min_value=0, max_value=10, value=0)
            new_education = st.selectbox("Education", df['Education'].dropna().unique())
            new_occupation = st.selectbox("Occupation", df['Occupation'].dropna().unique())
            new_home_owner = st.selectbox("Home Owner", ["Yes", "No"])
        with c3:
            new_cars = st.number_input("Cars", min_value=0, max_value=10, value=1)
            new_commute = st.selectbox("Commute Distance", df['Commute Distance'].dropna().unique())
            new_region = st.selectbox("Region", df['Region'].dropna().unique())
            new_age = st.number_input("Age", min_value=18, max_value=100, value=30)
            
        if st.form_submit_button("บันทึกข้อมูลลงไฟล์ CSV"):
            new_row = pd.DataFrame({
                'ID': [new_id], 'Marital Status': [new_marital], 'Gender': [new_gender],
                'Income': [new_income], 'Children': [new_children], 'Education': [new_education],
                'Occupation': [new_occupation], 'Home Owner': [new_home_owner], 'Cars': [new_cars],
                'Commute Distance': [new_commute], 'Region': [new_region], 'Age': [new_age],
                'Purchased Bike': [new_purchased]
            })
            
            updated_df = pd.concat([df, new_row], ignore_index=True)
            updated_df.to_csv(FILE_PATH, index=False)
            
            st.success("✅ บันทึกข้อมูลสำเร็จ! โมเดลจะนำข้อมูลนี้ไปใช้เรียนรู้ในการรันแอปครั้งต่อไป")
            time.sleep(1)
            st.rerun()

    # ----------------------------------------
    # 6.4 ลบข้อมูลลูกค้าออกจากฐานข้อมูล (ฟีเจอร์ใหม่)
    # ----------------------------------------
    st.markdown("---")
    st.subheader("🗑️ ลบข้อมูลออกจากฐานข้อมูล")
    st.caption("เลือกรหัส ID ของข้อมูลที่ต้องการลบออกจากระบบ (คำเตือน: ลบแล้วไม่สามารถกู้คืนได้)")
    
    available_ids = df['ID'].tolist()
    
    if available_ids:
        with st.form("delete_data_form"):
            col_del1, col_del2 = st.columns([3, 1])
            with col_del1:
                delete_id = st.selectbox("เลือก ID ที่ต้องการลบ:", available_ids)
            with col_del2:
                st.markdown("<br>", unsafe_allow_html=True) # เว้นบรรทัดให้ปุ่มตรงกับกล่องเลือก
                delete_button = st.form_submit_button("🚨 ยืนยันการลบ", type="primary")
                
            if delete_button:
                # ดึงข้อมูลที่ไม่ใช่ ID ที่ถูกเลือก
                updated_df = df[df['ID'] != delete_id]
                
                # เซฟข้อมูลใหม่ทับไฟล์เดิม
                updated_df.to_csv(FILE_PATH, index=False)
                
                st.success(f"✅ ลบข้อมูล ID {delete_id} ออกจากระบบเรียบร้อยแล้ว!")
                time.sleep(1)
                st.rerun()
    else:
        st.info("ไม่มีข้อมูลในระบบให้ลบ")