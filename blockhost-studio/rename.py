import os

dirs_to_ignore = {'.git', '.venv', 'venv', '__pycache__'}
files_to_ignore = {'uv.lock', 'pylovable.db', 'rename.py'}

def replace_in_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    new_content = content.replace('pylovable', 'trivia').replace('PyLovable', 'Trivia').replace('PYLOVABLE', 'TRIVIA')
    
    if new_content != content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Updated {filepath}")

for root, dirs, files in os.walk('.'):
    dirs[:] = [d for d in dirs if d not in dirs_to_ignore]
    for file in files:
        if file in files_to_ignore or file.endswith(('.pyc', '.png', '.jpg', '.db')):
            continue
        filepath = os.path.join(root, file)
        try:
            replace_in_file(filepath)
        except Exception as e:
            print(f"Could not process {filepath}: {e}")

