# Minidex

Plava prodavnica sa admin panelom za dodavanje i brisanje proizvoda.

## Pokretanje lokalno

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
ADMIN_PASSWORD="izaberi-jaku-lozinku" .venv/bin/python app.py
```

Sajt je na `http://localhost:5000`. Admin prijava je na `/admin/login`.

## Render

1. Napravi novi Web Service iz GitHub repozitorijuma.
2. Render čita `render.yaml`.
3. Pri postavljanju unesi `ADMIN_PASSWORD`.
