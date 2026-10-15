import streamlit as st

st.title("Green Circles Hackathon")

user_input = st.text_input("Enter something")
location = st.text_input("Enter your location")

if st.button("Submit"):
    st.write("Received:", user_input)
    st.write("Location:", location)
