"""Lance 4tafy :  python main.py   (ou double-clic sur 4tafy.pyw pour ne voir que l'interface)"""
import importlib.util
import os
import runpy

if __name__ == "__main__":
    if importlib.util.find_spec("PySide6") is None:
        # Python sans les composants de 4tafy : le lanceur 4tafy.pyw retrouve le bon Python
        # (ou propose d'installer les composants)
        runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "4tafy.pyw"), run_name="__main__")
    else:
        from fourtafy.app import run
        run()
