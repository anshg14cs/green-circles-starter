import streamlit as st

st.title("Green Circles Hackathon")

user_input = st.text_input("Enter something")

if st.button("Submit"):
    st.write("Received:", user_input)