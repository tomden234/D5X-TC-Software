# DTC (5X) - Befehlsnamen "D5X_..." in Kalico/Klipper nutzbar machen
#
# Aufgabe 5 (10.12.2026, Test in der VM mit echtem Kalico): Klipper zerlegt jede G-Code-Zeile mit
# dem Muster ([A-Z_]+|[A-Z*]) und nimmt die ersten drei Teile als Befehl. Aus "D5X_TOOL T=3" wird so
# der Befehl "D5", aus "_D5X_NOTIFY" der Befehl "_D5". Kalico verweigert deshalb schon beim Laden
# jeden Befehl mit Ziffer an zweiter Stelle ("Can't register 'D5X_TOOL' as it is an invalid name"),
# und "_D5X_..."-Makros wuerden zwar angelegt, aber nie gefunden. printer.cfg lud damit nicht.
#
# Statt alle Namen in App, Slicer, Twin und Anleitungen umzubenennen (Regel 5: interne Namen d5x_*
# bleiben), faengt dieses Modul die Anmeldung solcher Befehle ab und legt je Praefix EINEN Verteiler
# an ("D5" und "_D5"). Der Verteiler liest den vollen Namen aus der Zeile und ruft den richtigen
# Befehl mit den ueblichen NAME=WERT-Parametern auf. Hilfe/Autovervollstaendigung (gcode.commands)
# zeigen die vollen Namen.
#
# MUSS als erster Abschnitt in printer.cfg stehen (vor allen [include]).
# Haengt an Kalico-Interna (register_command, ready_gcode_handlers, _get_extended_params, GCodeCommand._command);
# die VM-Tests (Aufgabe 5) pruefen das gegen den eingesetzten Kalico-Stand.
#
# Copyright (C) 2026 DTC (5X) - GPL-3.0 wie Klipper/Kalico
import logging
import re

ARGS_R = re.compile(r'([A-Z_]+|[A-Z*])')         # wie gcode.py (args_r)
NAME_R = re.compile(r'^\s*(?:[nN][0-9]+\s*)?([A-Za-z_][A-Za-z0-9_]*)')


def parser_schluessel(name):
    """welchen Befehl Klipper aus einer Zeile mit diesem Namen liest"""
    return ''.join(ARGS_R.split(name.upper())[:3]).strip()


def braucht_verteiler(name):
    return parser_schluessel(name) != name.upper()


class D5xBefehle(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        self.befehle = {}          # voller Name -> Funktion (erwartet NAME=WERT-Parameter)
        self.verteiler = set()     # "D5", "_D5"
        self._orig = self.gcode.register_command
        self.gcode.register_command = self._register_command
        self.gcode.register_command('D5X_BEFEHLE', self.cmd_D5X_BEFEHLE,
                                    desc='Liste der D5X-Befehle (Verteiler fuer Namen mit Ziffer)')

    def _register_command(self, cmd, func, when_not_ready=False, desc=None, **kw):
        if not braucht_verteiler(cmd):
            return self._orig(cmd, func, when_not_ready=when_not_ready, desc=desc, **kw)
        name = cmd.upper()
        handlers = self.gcode.ready_gcode_handlers
        if func is None:                               # abmelden
            alt = self.befehle.pop(name, None)
            handlers.pop(name, None)
            self.gcode.gcode_help.pop(name, None)
            return alt
        if name in self.befehle:
            raise self.printer.config_error('gcode command %s already registered' % (name,))
        if when_not_ready:
            raise self.printer.config_error('d5x_befehle: %s vor "ready" geht nicht' % (name,))
        schluessel = parser_schluessel(name)
        if schluessel not in self.verteiler:
            vorhanden = handlers.get(schluessel)
            if vorhanden is not None:
                raise self.printer.config_error(
                    'd5x_befehle: %s kollidiert mit vorhandenem Befehl %s' % (name, schluessel))
            handlers[schluessel] = self._verteilen
            self.verteiler.add(schluessel)
        self.befehle[name] = func
        handlers[name] = self._verteilen               # nur fuer Hilfe/Autovervollstaendigung
        if desc is None and getattr(func, '__doc__', None):
            desc = func.__doc__
        if desc is not None:
            self.gcode.gcode_help[name] = desc

    def _verteilen(self, gcmd):
        zeile = gcmd.get_commandline()
        m = NAME_R.match(zeile)
        name = m.group(1).upper() if m else ''
        func = self.befehle.get(name)
        if func is None:
            raise gcmd.error('Unknown command:"%s"' % (name or zeile,))
        gcmd._command = name
        return func(self.gcode._get_extended_params(gcmd))

    def cmd_D5X_BEFEHLE(self, gcmd):
        gcmd.respond_info('%d D5X-Befehle ueber Verteiler %s:\n%s' % (
            len(self.befehle), ', '.join(sorted(self.verteiler)), ' '.join(sorted(self.befehle))))


def load_config(config):
    return D5xBefehle(config)
