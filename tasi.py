import os, shutil

klasor = os.path.dirname(os.path.abspath(__file__))
paketler = ["gurkan_ai_08B_aktar", "gurkan_ai_12_not_aktar", "gurkan_ai_kaynakli_not_aktar",
            "gurkan_ai_p09_aktar", "gurkan_ai_p10b_aktar", "gurkan_ai_paket_06_aktar",
            "gurkan_ai_paket_07_aktar", "gurkan_ai_v07_not_aktar",
            "jarvis_paket_05_aktar", "jarvis_bilgi_ekle"]
eskiler = ["gurkan_ai_content_studio_0_2", "gurkan_ai_content_studio_0_3",
           "gurkan_ai_content_studio_v0_5_duzeltilmis", "saglik.py"]

for hedef, liste in (("paketler", paketler), ("_arsiv", eskiler)):
    os.makedirs(os.path.join(klasor, hedef), exist_ok=True)
    for m in liste:
        kaynak = os.path.join(klasor, m + ".py")
        if os.path.exists(kaynak):
            shutil.move(kaynak, os.path.join(klasor, hedef, m + ".py"))
            print(f"{m}.py -> {hedef}")
        else:
            print(f"YOK: {m}.py")