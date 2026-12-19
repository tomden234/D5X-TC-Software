"""Prüfstand Detailerkennung D5X – Start: python pruefstand.py [--stunden 12]"""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from pruefstand.app import main
    main()
