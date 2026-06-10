from core.local_ms_mailbox import parse_xinlan_common_rows


def test_parse_xinlan_four_column_row_infers_outlook_imap_fallback():
    text = (
        "SaisonTahu38+UhDegP@outlook.com----6m73AKUgl----"
        "9e5f94bc-e8a4-4e73-b8be-63364c29d753----M.REFRESH"
    )

    rows = parse_xinlan_common_rows(text)

    assert len(rows) == 1
    entry = rows[0]
    assert entry.graph_ready is True
    assert entry.imap_ready is True
    assert entry.imap_host == "imap-mail.outlook.com"
    assert entry.imap_port == "993"
    assert entry.imap_security == "ssl"
