"""Small page building blocks shared by the views."""
import re
from pathlib import Path

import pandas as pd
import streamlit as st


def header(title: str, caption: str):
    st.title(title)
    st.caption(caption)


def metrics(items):
    """A row of stat tiles from (label, value) or (label, value, help) tuples."""
    for column, item in zip(st.columns(len(items)), items):
        label, value, *note = item
        column.metric(label, value, help=note[0] if note else None, border=True)


def table(frame: pd.DataFrame, file_name: str, *, key=None, **kwargs):
    """A dataframe with a CSV download under it."""
    kwargs.setdefault("hide_index", True)
    st.dataframe(frame, width="stretch", **kwargs)
    st.download_button("Download CSV", frame.to_csv(index=not kwargs["hide_index"]),
                       file_name=file_name, mime="text/csv", key=key or f"csv-{file_name}")


def table_view(frame: pd.DataFrame, file_name: str, label="Show the numbers", **kwargs):
    with st.expander(label):
        table(frame, file_name, **kwargs)


def markdown_report(path: Path):
    """Render a project Markdown file, showing its local images in place.

    Streamlit cannot load images by relative path and links to other files
    would lead nowhere, so images are drawn with st.image and local links are
    reduced to their text.
    """
    buffer = []

    def flush():
        text = "\n".join(buffer)
        buffer.clear()
        text = re.sub(r"(?<!!)\[([^\]]+)\]\((?!https?://)[^)]*\)", r"\1", text)
        if text.strip():
            st.markdown(text)

    for line in path.read_text(encoding="utf-8").splitlines():
        image = re.fullmatch(r"\s*!\[([^\]]*)\]\(([^)]+)\)\s*", line)
        if image and (path.parent / image.group(2)).is_file():
            flush()
            st.image(str(path.parent / image.group(2)), caption=image.group(1))
        else:
            buffer.append(line)
    flush()
