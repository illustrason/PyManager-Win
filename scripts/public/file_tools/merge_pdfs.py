"""Merge the PDF files of a folder into a single PDF, in an order that is easy to choose.

How to choose the order:
  1. Run once with LIST_ONLY = True: the files are printed with a number.
  2. Type the numbers in ORDER, e.g. "3, 1, 2" (parts of file names work too, e.g. "cover, 3, annex").
  3. Run again with LIST_ONLY = False.
Files left out of ORDER are added at the end (or skipped, see ADD_REMAINING).
"""
import os
import re
import sys
from datetime import datetime

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
INPUT_DIR = "input"              # Folder containing the PDFs (relative to this script, or absolute) @expose
OUTPUT_DIR = "output"            # Folder where the merged PDF is written @expose
OUTPUT_NAME = "merged.pdf"       # Name of the merged PDF @expose
LIST_ONLY = False                # True = only print the numbered list of PDFs, merge nothing @expose
SORT_BY = "name"                 # Base order: "name", "date" (oldest first) or "size" @expose
REVERSE = False                  # Reverse the base order @expose
ORDER = ""                       # Custom order: numbers or parts of names, separated by commas (e.g. "3, 1, 2") @expose
ADD_REMAINING = True             # Add the files not named in the custom order at the end @expose
ADD_BOOKMARKS = True             # Add one bookmark per merged file (named after the file) @expose
OVERWRITE = False                # Replace an existing output file instead of creating merged_2.pdf, ... @expose

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def natural_key(text):
    """Sort key where "file2" comes before "file10"."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text)]


def list_pdfs(input_dir):
    """PDF files of the folder (sub-folders not included), in the base order."""
    names = [n for n in os.listdir(input_dir)
             if n.lower().endswith(".pdf") and os.path.isfile(os.path.join(input_dir, n))]
    if SORT_BY == "name":
        names.sort(key=natural_key)
    elif SORT_BY == "date":
        names.sort(key=lambda n: (os.path.getmtime(os.path.join(input_dir, n)), natural_key(n)))
    elif SORT_BY == "size":
        names.sort(key=lambda n: (os.path.getsize(os.path.join(input_dir, n)), natural_key(n)))
    else:
        sys.exit(f'Unknown SORT_BY value: "{SORT_BY}". Use "name", "date" or "size".')
    if REVERSE:
        names.reverse()
    return names


def apply_custom_order(names):
    """Reorder the files following ORDER (numbers from the printed list, or parts of names)."""
    tokens = [t.strip() for t in re.split(r"[,;\n]+", ORDER) if t.strip()]
    if not tokens:
        return names
    chosen = []
    for token in tokens:
        if token.isdigit():
            number = int(token)
            if not 1 <= number <= len(names):
                sys.exit(f"ORDER: number {number} is out of range (1 to {len(names)}).")
            name = names[number - 1]
        else:
            matches = [n for n in names if token.lower() in n.lower()]
            if not matches:
                sys.exit(f'ORDER: no PDF name contains "{token}".')
            if len(matches) > 1:
                sys.exit(f'ORDER: "{token}" matches several files ({", ".join(matches)}). '
                         "Use a longer part of the name or the number.")
            name = matches[0]
        if name in chosen:
            print(f"  Warning: {name} is named twice in ORDER, it is merged twice.")
        chosen.append(name)
    if ADD_REMAINING:
        chosen += [n for n in names if n not in chosen]
    return chosen


def output_path(output_dir):
    name = OUTPUT_NAME if OUTPUT_NAME.lower().endswith(".pdf") else OUTPUT_NAME + ".pdf"
    path = os.path.join(output_dir, name)
    if OVERWRITE or not os.path.exists(path):
        return path
    stem = name[:-4]
    counter = 2
    while os.path.exists(os.path.join(output_dir, f"{stem}_{counter}.pdf")):
        counter += 1
    return os.path.join(output_dir, f"{stem}_{counter}.pdf")


def main():
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        sys.exit("The pypdf library is missing: install it with  pip install pypdf")

    input_dir = os.path.join(SCRIPT_DIR, INPUT_DIR)
    output_dir = os.path.join(SCRIPT_DIR, OUTPUT_DIR)
    if not os.path.isdir(input_dir):
        sys.exit(f"Input folder not found: {input_dir}")

    names = list_pdfs(input_dir)
    if not names:
        sys.exit(f"No PDF file in {input_dir}")

    print(f"{len(names)} PDF file(s) found (sorted by {SORT_BY}{', reversed' if REVERSE else ''}):")
    for number, name in enumerate(names, start=1):
        print(f"  {number:>3}. {name}")

    if LIST_ONLY:
        print('\nType the numbers in the desired order in "Custom order" (e.g. "3, 1, 2"), '
              'then run again with "only print the list" switched off.')
        return

    ordered = apply_custom_order(names)
    if len(ordered) < 2:
        print("\nNote: only one file is selected.")

    print("\nMerge order:")
    writer = PdfWriter()
    total_pages = 0
    for position, name in enumerate(ordered, start=1):
        path = os.path.join(input_dir, name)
        reader = PdfReader(path)
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")   # works for PDFs with an empty user password
            except Exception:
                unlocked = 0
            if not unlocked:
                sys.exit(f"{name} is protected by a password: remove the protection first.")
        pages = len(reader.pages)
        bookmark = os.path.splitext(name)[0] if ADD_BOOKMARKS else None
        writer.append(reader, outline_item=bookmark)
        total_pages += pages
        print(f"  {position:>3}. {name}  ({pages} page{'s' if pages != 1 else ''})")

    os.makedirs(output_dir, exist_ok=True)
    target = output_path(output_dir)
    writer.add_metadata({"/Producer": "PyManager merge_pdfs",
                         "/CreationDate": datetime.now().strftime("D:%Y%m%d%H%M%S")})
    with open(target, "wb") as handle:
        writer.write(handle)
    writer.close()
    print(f"\nDone: {total_pages} page(s) written to {target}")


if __name__ == "__main__":
    main()
