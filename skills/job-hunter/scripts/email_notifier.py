#!/usr/bin/env python3
"""
email_notifier.py — Convert the daily Markdown report to HTML and send by email.

Gmail does NOT render Markdown natively; HTML is required for a readable email.
This script converts the .md report to styled HTML and sends it via Gmail SMTP.

Usage:
  python email_notifier.py \\
    --report data/history/2026-03-18.md \\
    --to you@gmail.com \\
    --date 2026-03-18

Required environment variables:
  GMAIL_SENDER        Gmail address used to send (e.g. sender@gmail.com)
  GMAIL_APP_PASSWORD  Gmail App Password — NOT your regular password.
                      Generate at: https://myaccount.google.com/apppasswords
                      (requires 2FA enabled on the account)

Optional environment variables:
  GMAIL_SUBJECT_PREFIX  Prefix for the email subject (default: "[Job Hunt]")

Requires:
  pip install markdown
"""

import argparse
import os
import smtplib
import ssl
import sys
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

try:
    import markdown
except ImportError:
    print(
        "ERROR: 'markdown' package not installed. Run: pip install markdown",
        file=sys.stderr,
    )
    sys.exit(1)

# ── SMTP constants ────────────────────────────────────────────────────────────

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587          # STARTTLS

# ── HTML template ─────────────────────────────────────────────────────────────

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{subject}</title>
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
                 Helvetica, Arial, sans-serif;
    font-size: 15px;
    line-height: 1.6;
    color: #1a1a1a;
    background: #f5f5f5;
    margin: 0;
    padding: 20px;
  }}
  .wrapper {{
    max-width: 720px;
    margin: 0 auto;
    background: #ffffff;
    border-radius: 8px;
    padding: 32px 40px;
    box-shadow: 0 1px 4px rgba(0,0,0,.10);
  }}
  h1 {{
    font-size: 22px;
    color: #111;
    border-bottom: 2px solid #e0e0e0;
    padding-bottom: 10px;
    margin-top: 0;
  }}
  h2 {{
    font-size: 17px;
    color: #222;
    margin-top: 28px;
    margin-bottom: 6px;
    border-left: 4px solid #4a90e2;
    padding-left: 10px;
  }}
  h3 {{
    font-size: 15px;
    color: #333;
    margin-top: 20px;
    margin-bottom: 4px;
  }}
  p {{ margin: 6px 0 10px; }}
  ul, ol {{ margin: 6px 0 10px; padding-left: 22px; }}
  li {{ margin-bottom: 3px; }}
  a {{ color: #4a90e2; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  table {{
    border-collapse: collapse;
    width: 100%;
    font-size: 13px;
    margin: 12px 0;
  }}
  th {{
    background: #f0f4f8;
    text-align: left;
    padding: 7px 10px;
    border: 1px solid #dde3ea;
    font-weight: 600;
  }}
  td {{
    padding: 6px 10px;
    border: 1px solid #dde3ea;
    vertical-align: top;
  }}
  tr:nth-child(even) td {{ background: #fafbfc; }}
  hr {{
    border: none;
    border-top: 1px solid #e8e8e8;
    margin: 20px 0;
  }}
  code {{
    background: #f3f4f6;
    border-radius: 4px;
    padding: 1px 5px;
    font-family: "SF Mono", "Fira Code", "Consolas", monospace;
    font-size: 13px;
  }}
  pre {{
    background: #f3f4f6;
    border-radius: 6px;
    padding: 14px 16px;
    overflow-x: auto;
    font-size: 13px;
  }}
  blockquote {{
    margin: 10px 0;
    padding: 8px 14px;
    border-left: 4px solid #c8d3de;
    color: #555;
    background: #f8f9fa;
  }}
  /* Score badges via strong tag in tables */
  strong {{ color: #111; }}
  .footer {{
    margin-top: 32px;
    padding-top: 12px;
    border-top: 1px solid #e0e0e0;
    font-size: 12px;
    color: #888;
  }}
</style>
</head>
<body>
<div class="wrapper">
{body}
<div class="footer">
  Enviado por <strong>job-hunter-skill</strong> · {date}
</div>
</div>
</body>
</html>
"""


# ── Conversion ────────────────────────────────────────────────────────────────

def md_to_html(md_text: str, subject: str, send_date: str) -> str:
    """Convert Markdown text to a complete, styled HTML email."""
    # Extensions: tables, fenced code, nl2br for line breaks in lists
    body_html = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "nl2br", "sane_lists"],
    )
    return HTML_TEMPLATE.format(subject=subject, body=body_html, date=send_date)


# ── Sending ───────────────────────────────────────────────────────────────────

def send_email(
    sender: str,
    app_password: str,
    recipient: str,
    subject: str,
    html_body: str,
    md_body: str,
) -> None:
    """
    Send an email with both HTML and plain-text (Markdown) parts.
    Email clients that cannot render HTML will fall back to the plain-text part.
    """
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient

    # Plain-text fallback (the original Markdown is readable as plain text)
    msg.attach(MIMEText(md_body, "plain", "utf-8"))
    # HTML preferred part (email clients pick the last/best they support)
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    context = ssl.create_default_context()
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(sender, app_password)
        server.sendmail(sender, recipient, msg.as_string())


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Convert the daily job hunt report to HTML and either send it via "
            "Gmail SMTP or print the HTML to stdout for use with MCP Gmail."
        )
    )
    parser.add_argument(
        "--report", required=True, metavar="FILE",
        help="Path to the daily Markdown report (.md)"
    )
    parser.add_argument(
        "--to", default="", metavar="EMAIL",
        help="Recipient email address (required unless --html-only is set)"
    )
    parser.add_argument(
        "--date", default=date.today().isoformat(),
        help="Report date YYYY-MM-DD used in subject and footer (default: today)"
    )
    parser.add_argument(
        "--subject-prefix", default="",
        help="Override subject prefix (default: from GMAIL_SUBJECT_PREFIX env or '[Job Hunt]')"
    )
    parser.add_argument(
        "--html-only", action="store_true",
        help=(
            "Convert the report to HTML and print it to stdout. "
            "Does NOT send any email. Use this to obtain the HTML body for MCP Gmail."
        )
    )
    args = parser.parse_args()

    # ── Load report ───────────────────────────────────────────────────────────
    report_path = Path(args.report)
    if not report_path.exists():
        print(f"ERROR: Report file not found: {args.report}", file=sys.stderr)
        sys.exit(1)

    md_text = report_path.read_text(encoding="utf-8")

    # ── Subject ───────────────────────────────────────────────────────────────
    prefix = (
        args.subject_prefix
        or os.environ.get("GMAIL_SUBJECT_PREFIX", "")
        or "[Job Hunt]"
    ).strip()
    subject = f"{prefix} Relatório de vagas — {args.date}"

    # ── HTML-only mode (for MCP Gmail integration) ────────────────────────────
    if args.html_only:
        html_body = md_to_html(md_text, subject, args.date)
        print(html_body)   # stdout — captured by the agent
        print(f"subject:{subject}", file=sys.stderr)
        return

    # ── SMTP send mode ────────────────────────────────────────────────────────
    if not args.to:
        print("ERROR: --to is required unless --html-only is set.", file=sys.stderr)
        sys.exit(1)

    sender = os.environ.get("GMAIL_SENDER", "").strip()
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not sender or not app_password:
        print(
            "ERROR: GMAIL_SENDER and GMAIL_APP_PASSWORD environment variables are required.\n"
            "Generate an App Password at: https://myaccount.google.com/apppasswords\n"
            "(2-Step Verification must be enabled on the sending account.)",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Converting report to HTML ...", file=sys.stderr)
    html_body = md_to_html(md_text, subject, args.date)

    print(f"Sending to {args.to} via {sender} ...", file=sys.stderr)
    send_email(
        sender=sender,
        app_password=app_password,
        recipient=args.to,
        subject=subject,
        html_body=html_body,
        md_body=md_text,
    )
    print(f"Email sent successfully to {args.to}", file=sys.stderr)
    print(f"✉ Relatório enviado para {args.to}")


if __name__ == "__main__":
    main()
