import pandas as pd
import numpy as np
import xgboost as xgb
import pickle
from sklearn.model_selection import train_test_split

# ✅ Load the dataset
file_path = r"C:\Users\kalai\OneDrive\Desktop\logith\monthly_expense_dataset.xlsx"
df = pd.read_excel(file_path, engine="openpyxl")

# ✅ Extract the month columns (ignoring User_ID)
month_columns = df.columns[1:]  # Include all months

# ✅ Create an empty DataFrame for training data
training_data = []
target_values = []

# ✅ Generate multiple training samples per user
for _, row in df.iterrows():
    expenses = row[month_columns].values  # Convert row to NumPy array
    
    for num_months in range(1, len(expenses)):  # Ensure within valid range
        input_features = np.full(len(month_columns), np.nan)  # Start with NaN-filled array
        input_features[:num_months] = expenses[:num_months]  # Fill available months

        target = expenses[num_months]  # The next month's expense to predict
        
        if not np.isnan(target):  # Avoid training on missing target values
            training_data.append(input_features)
            target_values.append(target)

# ✅ Convert to DataFrame
X_train = pd.DataFrame(training_data, columns=month_columns)  # Maintain feature names
y_train = np.array(target_values)

# ✅ Replace NaN values with 0 (or use last known value if preferred)
X_train.fillna(0, inplace=True)

# ✅ Split into train and test sets
X_train, X_test, y_train, y_test = train_test_split(X_train, y_train, test_size=0.2, random_state=42)

# ✅ Train the Model (XGBoost Regressor)
model = xgb.XGBRegressor(objective='reg:squarederror', n_estimators=1000, learning_rate=0.05, max_depth=6)
model.fit(X_train, y_train)

# ✅ Save Model and Feature Names
model_path =  r"C:\Users\kalai\OneDrive\Desktop\expense\expense_prediction_model.pkl"

with open(model_path, "wb") as model_file:
    pickle.dump((model, month_columns.tolist()), model_file)  # Save both model & feature names

print(f"✅ Model trained and saved at: {model_path}")
