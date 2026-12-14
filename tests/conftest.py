import pytest

from rgpdf.folder_tab import FolderTab


@pytest.fixture(autouse=True)
def no_background_docx_prestart(monkeypatch):
    # Tabs would otherwise boot a real hidden WebView whenever the stored scope includes Word.
    monkeypatch.setattr(FolderTab, "PRESTART_DIRECT", False)
