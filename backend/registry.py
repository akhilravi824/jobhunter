"""Validate a user-supplied, authorized employer CSV; optional server-only upsert.

No source data bundled: confirm commercial redistribution rights and ranking year.
"""
import argparse
import csv
import re
import unicodedata
from backend.publish import Store

def slugify(value):
    return re.sub(r"[^a-z0-9]+","-",unicodedata.normalize("NFKD",value)
                  .encode("ascii","ignore").decode().lower()).strip("-")

def read_registry(path, year):
    rows, seen = [], set()
    with open(path,encoding="utf-8-sig",newline="") as f:
        reader = csv.DictReader(f)
        if not {"Rank","Company","Sector"}.issubset(reader.fieldnames or []):
            raise ValueError("Required CSV headers: Rank, Company, Sector")
        for line in reader:
            name = line["Company"].strip()
            slug = slugify(name)
            rank = int(line["Rank"])
            if not name or not slug or slug in seen or not 1 <= rank <= 1000:
                raise ValueError("Invalid or duplicate employer: "+name)
            seen.add(slug)
            rows.append({"name":name,"slug":slug,"sector":line["Sector"].strip(),
                         "fortune_rank":rank,"fortune_year":year})
    if not rows:
        raise ValueError("Empty employer registry")
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv")
    p.add_argument("--year",required=True,type=int)
    p.add_argument("--apply",action="store_true")
    args=p.parse_args()
    if not 1955 <= args.year <= 2100:
        p.error("Invalid ranking year")
    rows=read_registry(args.csv,args.year)
    print(f"Validated {len(rows)} unique employer slugs for {args.year}; membership accuracy not independently verified")
    if not args.apply:
        print("Dry run; no writes")
        return
    store=Store()
    count=0
    try:
        for row in rows:
            # Update only registry fields, not career-source or coverage fields.
            store.request("employers",{"on_conflict":"slug"},row)
            saved=store.request("employers",{"select":"slug,fortune_rank,fortune_year","slug":"eq."+row["slug"]})
            if len(saved or [])!=1 or saved[0]["fortune_rank"]!=row["fortune_rank"] or saved[0]["fortune_year"]!=row["fortune_year"]:
                raise RuntimeError("Registry readback mismatch")
            count+=1
    finally:
        print(f"Verified registry writes: {count}/{len(rows)}")

if __name__=="__main__":
    main()
