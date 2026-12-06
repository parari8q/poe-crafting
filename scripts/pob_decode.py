"""Decode a Path of Building export code into a JSON summary for the campaign guides.

Usage: python scripts/pob_decode.py <file-with-code> [out.json]

A PoB code is URL-safe base64 of zlib-compressed XML. The summary keeps what a guide needs:
class/ascendancy/level, every tree spec (title, tree version, allocated node ids, mastery choices),
every skill set (title, skills with gems and levels), item names and the author's notes.
"""
import base64
import json
import re
import sys
import xml.etree.ElementTree as ET
import zlib


def decode(code: str) -> ET.Element:
    code = re.sub(r"\s+", "", code)
    code = code.replace("-", "+").replace("_", "/")
    code += "=" * (-len(code) % 4)
    raw = base64.b64decode(code)
    return ET.fromstring(zlib.decompress(raw).decode("utf-8"))


def summarize(root: ET.Element) -> dict:
    build = root.find("Build")
    out = {
        "class": build.get("className") if build is not None else None,
        "ascendancy": build.get("ascendClassName") if build is not None else None,
        "level": int(build.get("level", 0)) if build is not None else None,
        "specs": [],
        "skillSets": [],
        "items": [],
        "notes": "",
    }
    tree = root.find("Tree")
    if tree is not None:
        for spec in tree.findall("Spec"):
            nodes = [int(n) for n in (spec.get("nodes") or "").split(",") if n.strip().isdigit()]
            masteries = re.findall(r"\{(\d+),(\d+)\}", spec.get("masteryEffects") or "")
            out["specs"].append({
                "title": spec.get("title") or "",
                "treeVersion": spec.get("treeVersion"),
                "classId": spec.get("classId"),
                "ascendClassId": spec.get("ascendClassId"),
                "nodes": nodes,
                "masteries": [[int(a), int(b)] for a, b in masteries],
                "url": (spec.findtext("URL") or "").strip(),
                "attr": {n: k[0].upper() for ov in spec.iter("AttributeOverride")
                         for k in ("strNodes", "dexNodes", "intNodes")
                         for n in (ov.get(k) or "").split(",") if n.strip()},
            })
    skills = root.find("Skills")
    if skills is not None:
        sets = skills.findall("SkillSet") or [skills]
        for ss in sets:
            entry = {"title": ss.get("title") or "", "skills": []}
            for sk in ss.findall("Skill"):
                gems = [{
                    "name": g.get("nameSpec") or g.get("skillId") or "",
                    "level": int(g.get("level", 0) or 0),
                    "quality": int(g.get("quality", 0) or 0),
                    "enabled": g.get("enabled", "true") == "true",
                } for g in sk.findall("Gem")]
                if gems:
                    entry["skills"].append({"label": sk.get("label") or "", "slot": sk.get("slot") or "",
                                            "enabled": sk.get("enabled", "true") == "true", "gems": gems})
            out["skillSets"].append(entry)
    items = root.find("Items")
    if items is not None:
        for it in items.findall("Item"):
            lines = [l.strip() for l in (it.text or "").splitlines() if l.strip()]
            rarity = next((l.split(":", 1)[1].strip() for l in lines if l.lower().startswith("rarity:")), "")
            idx = next((i for i, l in enumerate(lines) if l.lower().startswith("rarity:")), -1)
            name = " / ".join(lines[idx + 1: idx + 3]) if idx >= 0 else (lines[0] if lines else "")
            out["items"].append({"rarity": rarity, "name": name})
    out["notes"] = (root.findtext("Notes") or "").strip()
    return out


if __name__ == "__main__":
    code = open(sys.argv[1], encoding="utf-8").read()
    data = summarize(decode(code))
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w", encoding="utf-8").write(text)
    print(f"class={data['class']} asc={data['ascendancy']} level={data['level']} "
          f"specs={[ (s['title'], len(s['nodes'])) for s in data['specs'] ]} "
          f"skillSets={[ (s['title'], len(s['skills'])) for s in data['skillSets'] ]} "
          f"items={len(data['items'])} notes={len(data['notes'])} chars")


META = ("Crafted:", "Prefix:", "Suffix:", "Quality:", "Sockets:", "Rune:", "LevelReq:", "Implicits:", "Unique ID:",
        "Item Level:", "Selected Variant:", "Has Alt Variant", "Variant:", "League:", "Source:", "Catalyst", "Talisman Tier:",
        "Corrupted", "Radius:", "Limited to:", "Requires", "Evasion:", "Armour:", "Energy Shield:", "Ward:", "Spirit:")


def _roll(line):
    m = re.search(r"\{range:([\d.]+)\}", line)
    r = float(m.group(1)) if m else 0.5
    tags = re.findall(r"\{(crafted|desecrated|enchant|rune|fractured|mutated|corrupted)\}", line)
    line = re.sub(r"\{[^}]*\}", "", line)
    def f(mm):
        lo, hi = float(mm.group(1)), float(mm.group(2))
        v = lo + (hi - lo) * r
        return str(int(round(v))) if lo.is_integer() and hi.is_integer() else f"{v:.1f}"
    line = re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", f, line)
    return line.strip(), tags


def parse_item(text):
    """PoB item text -> {rarity,name,base,req,sockets,runes,implicits,mods}"""
    lines = [l.strip() for l in (text or "").strip().splitlines() if l.strip()]
    out = {"rarity": "", "name": "", "base": "", "req": 0, "runes": [], "implicits": [], "mods": []}
    if not lines:
        return out
    i = 0
    if lines[0].startswith("Rarity:"):
        out["rarity"] = lines[0].split(":", 1)[1].strip().title(); i = 1
    out["name"] = lines[i] if i < len(lines) else ""
    if out["rarity"] in ("Rare", "Unique") and i + 1 < len(lines) and not lines[i + 1].startswith(META):
        out["base"] = lines[i + 1]; i += 2
    else:
        out["base"] = out["name"]; i += 1
    nimp = 0
    j = next((k for k in range(i, len(lines)) if lines[k].startswith("Implicits:")), None)
    head = lines[i:j] if j is not None else []
    for l in head:
        if l.startswith("Rune:") and "None" not in l:
            out["runes"].append(l.split(":", 1)[1].strip())
        elif l.startswith("LevelReq:"):
            out["req"] = int(re.sub(r"\D", "", l) or 0)
    if j is not None:
        nimp = int(re.sub(r"\D", "", lines[j]) or 0); i = j + 1
    rest = lines[i:]
    for k, l in enumerate(rest):
        txt, tags = _roll(l)
        if not txt:
            continue
        (out["implicits"] if k < nimp else out["mods"]).append([txt, "/".join(tags)] if tags else txt)
    return out


def item_sets(root):
    it = root.find("Items")
    if it is None:
        return []
    items = {i.get("id"): parse_item(i.text) for i in it.findall("Item")}
    sets = []
    for s in it.findall("ItemSet"):
        slots = [{"slot": x.get("name"), **items.get(x.get("itemId"), {})} for x in s.findall("Slot")
                 if x.get("itemId") not in (None, "0") and x.get("itemId") in items]
        sets.append({"id": int(s.get("id") or 0), "title": re.sub(r"\^\w", "", s.get("title") or ""), "slots": slots})
    return sets  # kolejność jak w PoB
