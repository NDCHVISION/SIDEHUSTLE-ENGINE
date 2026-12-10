import csv, json

# KDP US paperback royalty (Amazon.com), black ink
def print_cost(pages, large):
    if pages <= 110:
        return 2.84 if large else 2.30
    return 1.00 + pages * (0.017 if large else 0.012)

def royalty(price, pages, large=True):
    rate = 0.60 if price >= 9.99 else 0.50
    return round(price * rate - print_cost(pages, large), 2)

COMP = {1: 1.30, 2: 1.15, 3: 1.00, 4: 0.80, 5: 0.60}

def base_units(D, C, M):
    # steady-state units/month for Vol. 1 of a well-made title (months 3-12)
    # anchored so D3/C3/M2 ~ 5/mo (between WWM "typical" 2 and "better" 10)
    u = (1 + 2 * (D - 1)) * COMP[C] * (1 + 0.10 * (M - 2))
    return round(u, 1)

# name, line, format, audience, D, C, M(moat), season, price, pages, hours, notes
N = [
 ("Large-print themed word search for seniors (gardening, birds, decades)","Puzzle","Word search","Seniors / gift buyers",5,4,2,"Evergreen + Christmas",9.99,110,4,"Biggest puzzle market; win only with a tight theme and true large print (18pt grid)."),
 ("Large-print Bible word search (KJV, public domain)","Puzzle","Word search","Christian seniors, churches",5,4,3,"Christmas, Easter",9.99,110,5,"KJV text is public domain; church bulk buys."),
 ("Black history large-print word search for adults","Puzzle","Word search","Black adults, diaspora gifting",3,2,4,"Feb spike + Juneteenth",9.99,110,8,"Fact-check every name/date; series by theme (inventors, women, HBCUs)."),
 ("Black History Month kids activity book (word search + mazes + coloring)","Activity","Combo","Kids 6-10, parents, teachers",3,3,4,"Jan-Feb spike",9.99,100,10,"Reuses coloring art; classroom multi-buys."),
 ("Medical terminology crossword for nursing/med students","Puzzle","Crossword (clued)","Nursing/med/PA students",3,2,5,"Aug-Sep + May (Nurses Week, grad)",12.99,120,22,"Physician-written clues are a real moat; incumbents date to 2010-2014."),
 ("Nurse-themed word search gift book","Puzzle","Word search","Nurses, gift buyers",3,3,4,"May (Nurses Week), Christmas",9.99,110,5,"Gift angle; pair with med crossword series."),
 ("Pharmacology/drug-class word search (study aid)","Puzzle","Word search","Nursing/pharm students",2,2,5,"Back-to-school",9.99,110,8,"Accuracy is the product; you can verify."),
 ("Extra-easy activity book for memory loss (caregiver-bought)","Activity","Combo","Caregivers of seniors with dementia",4,3,4,"Evergreen + Mother's/Father's Day",10.99,100,12,"No cure/prevention claims; dignity-first design. Physician authorship lends trust."),
 ("Large-print easy sudoku for seniors","Puzzle","Sudoku","Seniors",5,5,1,"Evergreen",8.99,110,3,"Engine makes it trivial, but the shelf is flooded; low-priced incumbents."),
 ("Large-print kakuro / number puzzles","Puzzle","Number logic","Adult puzzlers",3,2,2,"Evergreen",9.99,110,4,"Vendor data claims high search volume with few listings - verify before scaling."),
 ("Large-print criss-cross (fill-in) crosswords for seniors","Puzzle","Fill-in crossword","Seniors",4,3,2,"Evergreen",9.99,110,6,"Code builds valid grids; easier to do well than clued crosswords."),
 ("Large-print word scramble for seniors","Puzzle","Word scramble","Seniors",2,2,2,"Evergreen",9.99,110,3,"Thinner shelf, smaller demand."),
 ("Number search for seniors","Puzzle","Number search","Seniors",2,1,2,"Evergreen",9.99,110,3,"Very thin shelf; low demand ceiling."),
 ("Sudoku for kids ages 8-12","Puzzle","Sudoku","Kids 8-12, parents",3,3,1,"Summer, holidays",8.99,100,3,""),
 ("Maze book for preschoolers ages 3-5","Activity","Mazes","Parents of 3-5s",4,4,1,"Evergreen",8.99,80,5,"Code-generated mazes; needs cute art."),
 ("Animal word search for kids","Puzzle","Word search","Kids 6-10",4,4,1,"Evergreen",8.99,100,4,""),
 ("Road trip activity book for kids","Activity","Combo","Families",3,3,2,"May-Aug",8.99,100,8,""),
 ("Sports trivia crossword for fans (no team trademarks)","Puzzle","Crossword (clued)","Sports fans, gift buyers",3,2,2,"Super Bowl, Father's Day, Christmas",9.99,110,15,"Avoid league/team marks in title/cover."),
 ("90s R&B / hip-hop nostalgia word search","Puzzle","Word search","Millennial / Gen X Black adults",2,2,3,"Christmas, birthdays",9.99,110,6,"Words/names only, no lyrics; avoid artist names in title."),
 ("Teacher appreciation word search gift","Puzzle","Word search","Teachers, gift buyers",3,3,2,"May, end of school, Christmas",9.99,110,4,""),
 ("Texas / Houston pride word search","Puzzle","Word search","Texans, tourists",2,1,3,"Evergreen",9.99,110,5,"Regional series template (repeat for other states)."),
 ("Africa geography word search for kids (countries, capitals, animals)","Puzzle","Word search","Kids 7-12, diaspora parents",2,1,4,"Feb + back-to-school",8.99,100,6,"Heritage imprint fit; homeschool angle."),
 ("African proverb cryptograms","Puzzle","Cryptogram","Adult puzzlers, diaspora",2,1,4,"Evergreen",9.99,110,6,"Novel; folk proverbs - cite origin carefully."),
 ("Logic grid puzzles for adults (6x9)","Puzzle","Logic grid","Adult puzzlers",3,3,2,"Evergreen",9.99,140,10,"Generator must guarantee a unique solution."),
 ("Christmas large-print word search (2027 season)","Puzzle","Word search","Seniors, stocking stuffers",5,4,2,"Oct-Dec only",9.99,110,4,"Publish by Sept; units concentrated in Q4."),
 ("Spanish-English bilingual word search for kids","Puzzle","Word search","Bilingual families, Texas",3,2,2,"Back-to-school",8.99,100,6,"Native-speaker check required."),
 ("Dot-to-dot for adults (extreme)","Activity","Dot-to-dot","Adults",3,2,2,"Evergreen",9.99,80,14,"Needs good source art; heavier production."),
 # Coloring baselines
 ("BASELINE: Kids Christmas coloring book (current project)","Coloring","Coloring","Kids / parents",4,5,1,"Nov-Dec only",8.99,104,14,"Licensed characters dominate; AI disclosure required; no Expanded Distribution."),
 ("BASELINE: Theme-stacked coloring (e.g., bold-line birds for seniors)","Coloring","Coloring","Seniors",3,3,2,"Evergreen + Q4",9.99,104,14,"Stacked themes still work; same AI/QA burden."),
]

rows = []
for (name, line, fmt, aud, D, C, M, season, price, pages, hrs, notes) in N:
    b = base_units(D, C, M)
    cons = round(b * 0.35, 1)
    up = round(b * 3.0, 1)
    large = "6x9" not in name
    r = royalty(price, pages, large)
    yr_base = round(b * 12 * r)
    # seasonal-only niches: base reflects annual average
    per_hr = round(yr_base / hrs, 1)
    rows.append(dict(name=name, line=line, fmt=fmt, aud=aud, D=D, C=C, M=M, season=season,
                     price=price, pages=pages, cost=round(print_cost(pages, large), 2), royalty=r,
                     cons=cons, base=b, up=up, mo_base=round(b * r, 2), yr_cons=round(cons*12*r),
                     yr_base=yr_base, yr_up=round(up*12*r), hrs=hrs, per_hr=per_hr, notes=notes))

# priority score: yearly base $ per production hour, with moat bonus
for r in rows:
    r["score"] = round(r["yr_base"] * (1 + 0.1 * (r["M"] - 2)) / (1 + r["hrs"]/40))

ranked = sorted([r for r in rows if not r["name"].startswith("BASELINE")], key=lambda r: -r["score"])
for i, r in enumerate(ranked, 1):
    r["rank"] = i
for r in rows:
    r.setdefault("rank", "-")

json.dump(rows, open("/home/claude/rows.json", "w"), indent=1)
for r in sorted(rows, key=lambda r: (r["rank"] == "-", r["rank"] if r["rank"] != "-" else 0)):
    print(r["rank"], r["name"][:55].ljust(55), r["royalty"], r["base"], r["yr_cons"], r["yr_base"], r["yr_up"], r["hrs"], r["score"])
