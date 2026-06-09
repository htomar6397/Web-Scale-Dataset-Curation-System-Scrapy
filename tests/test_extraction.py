import pytest
import time
from wsdcs.extraction.extractor import HTMLDocumentExtractor
from wsdcs.extraction.table import parse_tables
from bs4 import BeautifulSoup

def test_html_document_extractor_success():
    raw_html = """
    <html>
        <head>
            <title>My Test Article</title>
            <link rel="canonical" href="https://example.com/canonical-article">
            <meta name="author" content="Jane Doe">
        </head>
        <body>
            <header>
                <nav>Navigation links go here</nav>
            </header>
            <main id="content">
                <h1>Main Heading</h1>
                <p>This is a paragraph of the actual article body. It contains some text that we want to preserve.</p>
                <p>This is the second paragraph of the article. It provides more content. In order to pass the 100-token gate, we will write a lot of filler sentences. The system requires at least one hundred words or tokens in total. So, let us compose a few more long sentences about the web-scale dataset curation system pipeline which is very powerful, customizable, modular, and fast. We also want to ensure that this text does not trigger any safety flags and represents high-quality content. Let us add another long sentence here to ensure we comfortably exceed the one hundred token requirement. This is a very clean and complete sentence. And here is one more sentence just to be absolutely sure that we hit our target.</p>
            </main>
            <footer>
                <p>© 2026 Example Corp</p>
            </footer>
        </body>
    </html>
    """
    extractor = HTMLDocumentExtractor()
    meta, error = extractor.extract_and_validate(raw_html, "https://example.com/raw-url", time.time())
    
    assert error is None
    assert meta is not None
    assert meta.title == "My Test Article"
    assert meta.author == "Jane Doe"
    assert meta.canonical_url == "https://example.com/canonical-article"
    assert "actual article body" in meta.text
    # Header and nav must be removed
    assert "Navigation links" not in meta.text
    # Boilerplate check
    assert meta.language == "en"

def test_html_document_extractor_gate_failures():
    extractor = HTMLDocumentExtractor()
    
    # 1. Too short (fails token count gate)
    short_html = "<html><body><p>This is a short article paragraph.</p></body></html>"
    meta, error = extractor.extract_and_validate(short_html, "http://test.com", time.time())
    assert meta is None
    assert error is not None
    assert "token_count_gate_failed" in error

    # 2. Layout heavy (fails boilerplate ratio gate)
    layout_html = "<html><body>" + "<div>Menu option</div>" * 50 + "<p>Only this paragraph of text is here.</p></body></html>"
    meta, error = extractor.extract_and_validate(layout_html, "http://test.com", time.time())
    assert meta is None
    assert error is not None
    assert "boilerplate_gate_failed" in error

def test_table_parsing():
    html_with_table = """
    <table>
        <thead>
            <tr><th>Metric</th><th>Score</th></tr>
        </thead>
        <tbody>
            <tr><td>Accuracy</td><td>99%</td></tr>
            <tr><td>F1-Score</td><td>98%</td></tr>
        </tbody>
    </table>
    """
    soup = BeautifulSoup(html_with_table, "html.parser")
    tables = parse_tables(soup)
    
    assert len(tables) == 1
    table = tables[0]
    assert table["headers"] == ["Metric", "Score"]
    assert len(table["rows"]) == 2
    assert table["rows"][0]["Metric"] == "Accuracy"
    assert table["rows"][0]["Score"] == "99%"
    assert table["rows"][1]["Metric"] == "F1-Score"
    assert table["rows"][1]["Score"] == "98%"
