# سلسلة الأصول
1. `python3 tools/make_character.py` ← mannequin.glb (كل الحركات تضع مفاتيح لكل العظام).
2. `python3 tools/gen_sole.py` ← ثابت GUARD في main.gd (16 زاوية لصندوقي الحذاء).
3. `python3 tools/make_icons.py` ← الأيقونات.
4. tools/character_preview.png: رسم برمجي بـ glb_lib.sheet، ليس لقطة من اللعبة.

mannequin.glb.import يضبط remove_immutable_tracks=false لأن طبقة الهبوط تعدّل العظام فوق مفاتيح الحركة كل إطار.
fix_model.py وfix_anim.py وfix_torso.py وfix_hem.py أزيلت مع المجسم الذي كانت تعالجه.
