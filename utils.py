import diff_match_patch as dmp_module
from typing import Tuple

def generate_inline_diff(old_text: str, new_text: str) -> str:
    """
    Generates a GitHub-style inline diff in HTML/Markdown format.
    """
    dmp = dmp_module.diff_match_patch()
    diffs = dmp.diff_main(old_text, new_text)
    dmp.diff_cleanupSemantic(diffs)
    
    html = []
    for (op, data) in diffs:
        if op == 0:  # Equal
            html.append(data)
        elif op == 1:  # Insert
            html.append(f'<span style="background-color: #e6ffec; color: #24292f; border-radius: 2px;">{data}</span>')
        elif op == -1:  # Delete
            html.append(f'<span style="background-color: #ffebe9; color: #24292f; text-decoration: line-through; border-radius: 2px;">{data}</span>')
    
    return "".join(html).replace("\n", "<br>")

def generate_side_by_side_diff(old_text: str, new_text: str) -> Tuple[str, str]:
    """
    Prepares two versions for side-by-side display with highlights.
    """
    dmp = dmp_module.diff_match_patch()
    diffs = dmp.diff_main(old_text, new_text)
    dmp.diff_cleanupSemantic(diffs)
    
    left_html = []
    right_html = []
    
    for (op, data) in diffs:
        if op == 0:  # Equal
            left_html.append(data)
            right_html.append(data)
        elif op == 1:  # Insert (Right only)
            right_html.append(f'<span style="background-color: #e6ffec;">{data}</span>')
        elif op == -1:  # Delete (Left only)
            left_html.append(f'<span style="background-color: #ffebe9; text-decoration: line-through;">{data}</span>')
            
    return "".join(left_html).replace("\n", "<br>"), "".join(right_html).replace("\n", "<br>")

def save_as_markdown(filename: str, content: str):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)
