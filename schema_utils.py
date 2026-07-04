import re

def build_schema_from_tables(tables):
    parts = []
    for t in tables:
        name = t.get("name", "").strip()
        if not name:
            continue

        if "cols" in t:
            cols = [c.strip() for c in t["cols"].split(",") if c.strip()]
            if not cols:
                continue
            parts.append(f"[TABLE] {name} [COL] {' '.join(cols)}")
            continue

        columns = t.get("columns", [])
        primary_keys = set(t.get("primary_keys", []))
        foreign_keys = t.get("foreign_keys", {}) 

        if not columns:
            continue

        pk_cols, fk_cols, reg_cols = [], [], []
        for col in columns:
            if col in primary_keys:
                pk_cols.append(col)
            elif col in foreign_keys:
                ref = foreign_keys[col]
                ref_col = ref.split(".")[-1] if "." in ref else ref
                fk_cols.append(f"{col}→{ref_col}")
            else:
                reg_cols.append(col)

        part = f"[TABLE] {name}"
        if pk_cols:
            part += f" [PK] {' '.join(pk_cols)}"
        if fk_cols:
            part += f" [FK] {' '.join(fk_cols)}"
        if reg_cols:
            part += f" [COL] {' '.join(reg_cols)}"

        parts.append(part)

    return " | ".join(parts)


def parse_sql_file(content):
    tables = []

    pattern = re.compile(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)[`\"\]]?\s*\((.*?)\)\s*;",
        re.IGNORECASE | re.DOTALL,
    )

    for match in pattern.finditer(content):
        table_name = match.group(1)
        body = match.group(2)

        depth = 0
        current = ""
        parts = []
        for ch in body:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            if ch == "," and depth == 0:
                parts.append(current)
                current = ""
            else:
                current += ch
        if current.strip():
            parts.append(current)

        columns = []
        primary_keys = []
        foreign_keys = {}

        skip_keywords = {"primary", "foreign", "constraint", "unique", "key", "check", "index"}

        for part in parts:
            part = part.strip()
            if not part:
                continue

            first_word = part.split()[0].strip("`\"[]").lower()

            if first_word == "primary" or (first_word == "constraint" and "primary key" in part.lower()):
                pk_match = re.search(r"PRIMARY\s+KEY\s*\(([^)]+)\)", part, re.IGNORECASE)
                if pk_match:
                    for col in pk_match.group(1).split(","):
                        primary_keys.append(col.strip().strip("`\"[]"))
                continue

            if first_word == "foreign" or (first_word == "constraint" and "foreign key" in part.lower()):
                fk_match = re.search(
                    r"FOREIGN\s+KEY\s*\(([^)]+)\)\s*REFERENCES\s+[`\"\[]?(\w+)[`\"\]]?\s*\(([^)]+)\)",
                    part,
                    re.IGNORECASE,
                )
                if fk_match:
                    col = fk_match.group(1).strip().strip("`\"[]")
                    ref_table = fk_match.group(2).strip()
                    ref_col = fk_match.group(3).strip().strip("`\"[]")
                    foreign_keys[col] = f"{ref_table}.{ref_col}"
                continue

            if first_word in skip_keywords:
                continue

            col_name = part.split()[0].strip("`\"[]")
            columns.append(col_name)

            if "primary key" in part.lower():
                primary_keys.append(col_name)

            inline_fk = re.search(
                r"REFERENCES\s+[`\"\[]?(\w+)[`\"\]]?\s*\(([^)]+)\)", part, re.IGNORECASE
            )
            if inline_fk and col_name not in foreign_keys:
                ref_table = inline_fk.group(1).strip()
                ref_col = inline_fk.group(2).strip().strip("`\"[]")
                foreign_keys[col_name] = f"{ref_table}.{ref_col}"

        if columns:
            tables.append({
                "name": table_name,
                "columns": columns,
                "primary_keys": primary_keys,
                "foreign_keys": foreign_keys,
            })

    return tables