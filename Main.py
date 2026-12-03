import streamlit as st
import pickle
import pandas as pd
import requests
import numpy as np # <-- NEW: Needed for array summation in hybrid logic

# --- Configuration and Initialization ---
st.set_page_config(layout="wide")

# Initialize session state for login and history
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
if 'username' not in st.session_state:
    st.session_state['username'] = ''

# --- Utility Functions for Persistence ---

def load_users():
    """Loads the USERS dictionary from users.pkl."""
    try:
        with open('users.pkl', 'rb') as f:
            return pickle.load(f)
    except FileNotFoundError:
        return {} 

def save_users(users_dict):
    """Saves the updated USERS dictionary to users.pkl."""
    with open('users.pkl', 'wb') as f:
        pickle.dump(users_dict, f)

def load_history_data():
    """Loads the HISTORY dictionary from history.pkl."""
    try:
        with open('history.pkl', 'rb') as f:
            return pickle.load(f)
    except FileNotFoundError:
        return {} 

def save_history_data(history_dict):
    """Saves the updated HISTORY dictionary to history.pkl."""
    with open('history.pkl', 'wb') as f:
        pickle.dump(history_dict, f)

# Load users and history into session state on startup
USERS = load_users() 

# User history: a dictionary mapping username to a dict of {'searches': [], 'likes': []}
if 'history' not in st.session_state:
    st.session_state['history'] = load_history_data()

# Initialize session state for persistent recommendation results
if 'last_recommended_data' not in st.session_state:
    st.session_state['last_recommended_data'] = None
if 'last_recommended_movie' not in st.session_state:
    st.session_state['last_recommended_movie'] = None

# --- Core Recommendation Functions ---

def fetch_movie_details(movie_id):
    """Fetches poster, genres, release date, and overview from TMDB API."""
    url = "https://api.themoviedb.org/3/movie/{}?api_key=f7f2faaba0ad50095df7ea0802b878a7".format(movie_id)
    try:
        data = requests.get(url, timeout=5)
        data.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
        data = data.json()
        
        poster_path = data.get('poster_path')
        full_path = "https://image.tmdb.org/t/p/w500/" + poster_path if poster_path else "https://placehold.co/500x750/cccccc/333333?text=No+Poster"
        
        genres = ", ".join([g['name'] for g in data.get('genres', [])])
        release_date = data.get('release_date', 'N/A')
        overview = data.get('overview', 'No summary available.')
        
        return full_path, genres, release_date, overview
    except requests.exceptions.RequestException as e:
        print(f"API Request failed for movie ID {movie_id}: {e}")
        # Fallback values
        return "https://placehold.co/500x750/cccccc/333333?text=API+Error", "N/A", "N/A", "Failed to fetch details due to API error."

def recommend(option, liked_movies_titles):
    """Calculates top 5 recommendations and fetches their details, incorporating liked movies for hybrid boost."""
    
    movie_index = movies[movies["title"]==option].index[0]
    distances = similarity[movie_index]

    # --- Hybrid Boosting Logic (NEW) ---
    hybrid_distances = distances.copy()
    
    if liked_movies_titles:
        # Find the indices of the liked movies in the main DataFrame
        liked_movie_indices = movies[movies['title'].isin(liked_movies_titles)].index
        
        if not liked_movie_indices.empty:
            # Calculate the average similarity vector for the liked movies
            # This represents the user's general taste profile
            liked_similarity_sum = similarity[liked_movie_indices].sum(axis=0)
            
            # Add a small fraction (0.1 weight) of the liked vector to the current movie distances
            # This biases the current search towards the user's overall preference.
            hybrid_distances = distances + (0.1 * liked_similarity_sum)
            
    # Get top 6 from the hybrid distances, excluding the first one (which is the movie itself)
    movies_list = sorted(list(enumerate(hybrid_distances)),reverse=True,key=lambda x:x[1])[1:6]
    
    recommend_data = [] 
    
    for i in movies_list:
        movie_id = movies.iloc[i[0]].movie_id
        title = movies.iloc[i[0]].title
        
        poster, genres, release_date, overview = fetch_movie_details(movie_id)
        
        recommend_data.append({
            'title': title,
            'poster': poster,
            'genres': genres,
            'release_date': release_date[:4] if release_date != 'N/A' else 'N/A', # Get only the year
            'overview': overview
        })

    return recommend_data

# --- Authentication and UI Functions ---

def auth_section():
    """Displays the Login/Sign-Up form and handles authentication."""
    global USERS
    
    # Center the forms
    col_empty1, col_form, col_empty2 = st.columns([1, 2, 1])

    with col_form:
        st.title("🍿 Movie Recommender")
        st.markdown("---")
        
        login_tab, signup_tab = st.tabs(["🔒 Login", "✍️ Sign Up"])

        with login_tab:
            st.subheader("Login to Your Account")
            with st.form("login_form"):
                username = st.text_input("Username", key="login_user_input")
                password = st.text_input("Password", type="password", key="login_pass_input")
                submitted = st.form_submit_button("Login")

                if submitted:
                    if username in USERS and USERS[username] == password:
                        st.session_state['logged_in'] = True
                        st.session_state['username'] = username
                        st.success(f"Logged in as **{username}**!")
                        st.rerun()
                    else:
                        st.error("❌ Invalid username or password.")

        with signup_tab:
            st.subheader("Create a New Account")
            with st.form("signup_form"):
                new_user = st.text_input("Choose Username", key="signup_user_input")
                new_pass = st.text_input("Choose Password", type="password", key="signup_pass_input")
                confirm_pass = st.text_input("Confirm Password", type="password", key="signup_confirm_input")
                signup_submitted = st.form_submit_button("Sign Up")
                
                if signup_submitted:
                    if not new_user or not new_pass or not confirm_pass:
                        st.error("All fields are required.")
                    elif new_pass != confirm_pass:
                        st.error("Passwords do not match.")
                    elif new_user in USERS:
                        st.error("Username already exists. Please choose another.")
                    else:
                        # Successful Sign Up
                        USERS[new_user] = new_pass
                        save_users(USERS)
                        # NEW: Initialize history structure with both searches and likes
                        st.session_state['history'][new_user] = {'searches': [], 'likes': []} 
                        save_history_data(st.session_state['history']) 
                        st.success("✅ Account created successfully! Please proceed to the Login tab.")


# --- Main Application Logic ---

if __name__ == "__main__":
    
    # Load data
    try:
        similarity = pickle.load(open("similarity.pkl","rb"))
        movies = pickle.load(open("movies.pkl","rb"))
    except FileNotFoundError:
        st.error("Error: 'similarity.pkl' or 'movies.pkl' not found. Please ensure these files are in the same directory.")
        st.stop()
    except Exception as e:
        st.error(f"Error loading data: {e}")
        st.stop()

    # Check login status
    if not st.session_state['logged_in']:
        auth_section()
    else:
        # --- LOGGED IN APP CONTENT ---
        username = st.session_state['username']
        
        # ------------------ History Setup ------------------
        # Ensure user history exists and has the correct structure
        if username not in st.session_state['history'] or not isinstance(st.session_state['history'][username], dict):
             # Initialize or fix structure if needed (e.g., for old users from previous versions)
             st.session_state['history'][username] = {'searches': [], 'likes': []}
        
        history_data = st.session_state['history'][username]
        history_searches = history_data.get('searches', [])
        history_likes = history_data.get('likes', [])

        
        # ------------------ Sidebar Setup ------------------
        st.sidebar.title("Movie Recommender")
        
        # Display greeting and logout button
        st.sidebar.info(f"Welcome, **{username}**!")
        
        if st.sidebar.button("Logout"):
            st.session_state['logged_in'] = False
            st.session_state['username'] = ''
            st.rerun()

        st.sidebar.markdown("---")
        
        # 1. Selection Input
        option = st.sidebar.selectbox(
            "🎬 Select a Movie:", 
            movies['title'].values
        )

        recommend_button = st.sidebar.button("Get Recommendations")

        # 2. History Display
        st.sidebar.markdown("### Your Recent Searches")
        
        if history_searches:
            for movie_title in history_searches:
                st.sidebar.caption(f"- {movie_title}")
        else:
            st.sidebar.caption("No recent searches yet.")
            
        st.sidebar.markdown("---")
        st.sidebar.markdown(f"**👍 Liked Movies:** {len(history_likes)}")
        if len(history_likes) > 0:
            st.sidebar.caption("These influence your recommendations!")


        # ------------------ Main Content Setup ------------------
        st.title("🍿 Personalized Movie Recommendations")
        st.markdown("---") 

        if recommend_button:
            
            # --- History Update Logic (Searches) ---
            if option not in history_searches:
                history_searches.insert(0, option)
                history_data['searches'] = history_searches[:5] # Keep max 5 items
                save_history_data(st.session_state['history']) # Save history to file
            
            with st.spinner(f"Calculating top 5 recommendations for {option}..."):
                # NEW: Pass the user's liked movies to the recommend function
                recommended_data = recommend(option, history_likes)
            
            # --- Store Results for Persistent Display ---
            st.session_state['last_recommended_data'] = recommended_data
            st.session_state['last_recommended_movie'] = option
            
            st.rerun() 
        
        # --- Persistent Recommendation Display Block ---
        if st.session_state['last_recommended_data']:
            
            option = st.session_state['last_recommended_movie']
            recommended_data = st.session_state['last_recommended_data']

            st.subheader(f"Recommendations based on **{option}**:")
            
            cols = st.columns(5)
            
            for i, data in enumerate(recommended_data):
                with cols[i]:
                    st.image(data['poster'], use_container_width=True) 
                    st.markdown(f"**{data['title']}** ({data['release_date']})")
                    
                    # --- Metadata Display ---
                    with st.expander("Details"):
                        st.write(f"**Genres:** {data['genres']}")
                        st.markdown(f"**Summary:** {data['overview']}")
                        
                    # This button is now outside the 'if recommend_button' block
                    if st.button("👍 Like", key=f"like_{data['title']}"):
                         liked_title = data['title']
                         if liked_title not in history_likes:
                             history_likes.append(liked_title)
                             history_data['likes'] = history_likes # Update session state
                             save_history_data(st.session_state['history']) # <-- NEW: Save like to file
                             st.toast(f"💖 {liked_title} added to your liked list! New recommendations will be biased.", icon="✅")
                             # Force rerun to update the sidebar count and allow immediate re-recommendation
                             st.rerun()
                         else:
                            st.toast(f"You already liked {liked_title}!", icon="💡")

            
            st.markdown("---")
            st.markdown(f"*(**Tip:** Your last search, **{option}**, has been saved to your Recent Searches in the sidebar.)*")
