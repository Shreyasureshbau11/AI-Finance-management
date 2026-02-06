import pickle

# Replace 'your_file.pkl' with the actual file name
with open('expense_prediction_model.pkl', 'rb') as f:
    data = pickle.load(f)

print(data)  # Display the contents
