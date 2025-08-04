import streamlit as st
import docker
import os
import shutil
import re

client = docker.from_env()

def save_code_to_file(code, language, folder, user_input=""):
    os.makedirs(folder, exist_ok=True)
    file_name = {
        'python': 'main.py',
        'java': 'Main.java',
        'node': 'main.js',
        'c': 'main.c'
    }.get(language, 'main.txt')

    file_path = os.path.join(folder, file_name)
    with open(file_path, 'w') as f:
        f.write(code)

    if user_input:
        with open(os.path.join(folder, 'input.txt'), 'w') as f:
            f.write(user_input.strip() + "\n")

    return file_name

def extract_imports(code):
    pattern = r'^\s*(?:import|from)\s+([a-zA-Z0-9_]+)'
    matches = re.findall(pattern, code, re.MULTILINE)
    std_libs = {"sys", "os", "math", "time", "re", "random", "json", "datetime", "collections", "itertools"}
    third_party = [lib for lib in set(matches) if lib not in std_libs]
    return third_party

def execute_code_in_docker(file_name, language, folder, code=""):
    install_cmd = ""
    if language == "python" and code:
        required_libs = extract_imports(code)
        if required_libs:
            lib_list = ' '.join(required_libs)
            install_cmd = f"RUN pip install --no-cache-dir {lib_list}\n"

    dockerfile_content = {
        'python': (
            f"FROM python:3.11-slim\n"
            f"{install_cmd}"
            "COPY . /app/\n"
            "WORKDIR /app\n"
            "CMD [\"python\", \"main.py\"]"
        ),
        'java': (
            "FROM openjdk:11\n"
            "COPY . /app/\n"
            "WORKDIR /app\n"
            "RUN javac Main.java\n"
            "CMD [\"java\", \"Main\"]"
        ),
        'node': (
            "FROM node:alpine\n"
            "COPY . /app/\n"
            "WORKDIR /app\n"
            "CMD [\"node\", \"main.js\"]"
        ),
        'c': (
            "FROM gcc:latest\n"
            "COPY . /app/\n"
            "WORKDIR /app\n"
            "RUN gcc -o main main.c\n"
            "CMD [\"./main\"]"
        )
    }.get(language)

    dockerfile_path = os.path.join(folder, 'Dockerfile')
    with open(dockerfile_path, 'w') as f:
        f.write(dockerfile_content)

    image, _ = client.images.build(path=folder, tag='code-runner')
    container = client.containers.run(image.id, detach=True)
    container.wait()
    result = container.logs().decode('utf-8')
    container.remove()

    shutil.rmtree(folder)  # Clean up
    return result

# ---------- Streamlit UI ----------
st.title("🛠️ Code Runner in Docker")

code = st.text_area("💻 Enter your code here:")
language = st.selectbox("🧐 Select Language", ["python", "java", "node", "c"])
user_input = st.text_input("📥 Provide input (as stdin for input.txt):")

output = ""

if st.button("▶️ Run Code"):
    if code.strip():
        try:
            folder = os.path.join(os.getcwd(), "temp_code")
            file_name = save_code_to_file(code, language, folder, user_input)
            output = execute_code_in_docker(file_name, language, folder, code)
        except Exception as e:
            output = f"❌ Error occurred:\n{str(e)}"
    else:
        st.error("⚠️ Please enter some code to run.")

st.markdown("### 📟 Output:")
st.text_area("Output will appear here after running the code:", value=output, height=250)
