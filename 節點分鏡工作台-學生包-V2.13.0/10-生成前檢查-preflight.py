#!/usr/bin/env python3
"""成片指令生成前檢查：抓舊角色殘留詞、@Image 綁定與鏡頭秒數加總。

用法:
  preflight.py 指令.txt --human Anna,Apple
  preflight.py 指令.txt --cat 牛奶 --human Anna
  preflight.py 指令.txt --cast 牛奶:cat,小白:dog,Anna:human
  cat 指令.txt | preflight.py - --human Anna,Apple

只做文字檢查，不生成、不改檔。退出碼 0=通過，1=有問題，2=用法錯誤。
"""
import argparse, re, sys

SPECIES_TERMS = {
    "cat": ["Ragdoll", "布偶貓", "布偶型", "摺耳", "folded ears", "琥珀色眼睛",
            "amber eyes", "exactly one Ragdoll cat", "貓爪", "貓耳", "鬍鬚", "whiskers"],
    "dog": ["柴犬", "柯基", "貴賓犬", "拉布拉多", "黃金獵犬", "shiba inu", "corgi",
            "poodle", "labrador", "golden retriever", "狗爪", "狗耳", "搖尾巴", "吐舌頭"],
    "human": ["長直黑髮", "棕長髮", "瀏海", "校服", "human woman", "human female",
              "human man", "human male", "人類手指", "human hands", "人手"],
    "rabbit": ["垂耳兔", "兔耳", "長耳朵", "rabbit ears", "lop rabbit"],
    "bird": ["鸚鵡", "羽毛", "鳥喙", "翅膀", "parrot", "feathers", "beak"],
    "fish": ["金魚", "魚鰭", "魚尾", "魚鱗", "goldfish", "fins", "scales"],
    "horse": ["馬鬃", "馬蹄", "鬃毛", "mane", "hooves"],
}
# 通用殘留詞：陣容無貓狗等動物時出現才算（尾巴人貓狗都有，不單獨判定）
ANIMAL_ONLY = ["no second cat", "no extra cats", "第二隻貓", "不要人手", "no human hands"]
SPECIES_ZH = {"cat":"貓","dog":"狗","human":"人類","rabbit":"兔","bird":"鳥","fish":"魚","horse":"馬"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--human", default="", help="人類角色名，逗號分隔")
    ap.add_argument("--cat", default="", help="貓角色名，逗號分隔")
    ap.add_argument("--dog", default="", help="狗角色名，逗號分隔")
    ap.add_argument("--cast", default="", help="任意陣容，格式 名字:物種,名字:物種（cat/dog/human/rabbit/bird/fish/horse）")
    ap.add_argument("--images", type=int, default=None, help="實際附圖張數")
    a = ap.parse_args()
    text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
    humans = [x.strip() for x in a.human.split(",") if x.strip()]
    cats = [x.strip() for x in a.cat.split(",") if x.strip()]
    problems, notes = [], []

    # 1) 物種殘留：陣容沒有的物種詞彙出現在正文（負面詞行排除）
    cast = {}
    for name in humans: cast[name] = "human"
    for name in cats: cast[name] = "cat"
    for name in [x.strip() for x in a.dog.split(",") if x.strip()]: cast[name] = "dog"
    for item in [x.strip() for x in a.cast.split(",") if x.strip()]:
        if ":" in item:
            n, s = item.rsplit(":", 1); cast[n.strip()] = s.strip().lower()
    present = set(cast.values())
    if cast:
        clauses = re.split(r"[\n,，;；。]|Sound:", text)
        body = " ".join(c for c in clauses
                        if not re.search(r"不要|no |negative|負面", c, re.I))
        for sp, terms in SPECIES_TERMS.items():
            if sp in present: continue
            hits = [x for x in terms if x.lower() in body.lower()]
            if hits:
                problems.append(f"陣容（{'、'.join(f'{n}={SPECIES_ZH.get(s,s)}' for n,s in cast.items())}）沒有{SPECIES_ZH.get(sp,sp)}，卻出現{SPECIES_ZH.get(sp,sp)}殘留詞：{'、'.join(hits)}")
    # 3) @Image 引用 vs 附圖張數
    refs = sorted({int(n) for n in re.findall(r"@Image\s*(\d+)", text)})
    if refs:
        notes.append(f"@Image 引用：{refs}")
        if a.images is not None and refs and max(refs) > a.images:
            problems.append(f"引用到 @Image{max(refs)}，但實際附圖只有 {a.images} 張")
        missing = [n for n in range(1, max(refs) + 1) if n not in refs]
        if missing:
            notes.append(f"@Image 編號跳號，未引用：{missing}（確認是額外參考還是漏綁）")
    # 4) 鏡頭時間碼加總 vs 宣稱總長
    ranges = [(float(s), float(e)) for s, e in
              re.findall(r"\[\s*([\d.]+)\s*[–—-]\s*([\d.]+)\s*s\s*\]", text)]
    total_m = re.search(r"共\s*([\d.]+)\s*秒", text)
    if ranges:
        span = max(e for _, e in ranges)
        notes.append(f"鏡頭 {len(ranges)} 段，時間碼到 {span:g}s")
        gaps = [(ranges[i][1], ranges[i+1][0]) for i in range(len(ranges)-1)
                if abs(ranges[i][1] - ranges[i+1][0]) > 0.01]
        if gaps:
            problems.append(f"鏡頭時間碼不連續：{gaps}")
        if total_m and abs(float(total_m.group(1)) - span) > 0.01:
            problems.append(f"宣稱共 {total_m.group(1)} 秒，但時間碼只到 {span:g}s")
    # 5) Sound 段
    if "Sound" not in text and "擬音" not in text:
        notes.append("未找到 Sound／擬音段（若本來就無聲可忽略）")

    for n in notes:
        print(f"· {n}")
    if problems:
        for p in problems:
            print(f"✗ {p}")
        print("結果：先修上面問題再生成")
        return 1
    print("✓ 通過：沒抓到殘留詞／綁定／秒數問題")
    return 0

if __name__ == "__main__":
    sys.exit(main())
