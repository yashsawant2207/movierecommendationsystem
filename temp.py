import pickle
USERS = {
    "user1": "pass123", # Your initial dummy user
    "admin": "securepass" 
}
with open('users.pkl', 'wb') as f:
    pickle.dump(USERS, f)
print("users.pkl created with initial data.")