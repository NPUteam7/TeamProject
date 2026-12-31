from pathlib import Path
from dajeongi_knowledge import official_portable as api

if __name__=="__main__":
    with api.opened(Path(__file__).resolve().parent/"data") as index:
        print(api.VERSION,api.MANIFEST,len(index.cards),"verified")
