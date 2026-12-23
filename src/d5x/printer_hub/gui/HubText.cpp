// D5XSlicer (DTC) - printer hub (AP2): texts of the hub GUI in German and English.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "HubText.hpp"

#include "slic3r/GUI/GUI_App.hpp"

#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

static const std::unordered_map<std::string, const char *> &german_table()
{
    static const std::unordered_map<std::string, const char *> t = {
        // AP13, AP14, DT3
        {"Start service", "Dienst starten"},
        {"Reload", "Neu laden"},
        {"Open in browser", "Im Browser öffnen"},
        {"Set up cameras", "Kameras einrichten"},
        {"Endurance run (simulation only)", "Dauerlauf (nur Simulation)"},
        {"Endurance run", "Dauerlauf"},
        {"Prime station", "Prime-Station"},
        {"pellets", "Pellets"},
        {"counter not reported", "Zähler nicht gemeldet"},
        {"The service could not be started.", "Der Dienst konnte nicht gestartet werden."},
        {"The digital twin could not be started.", "Der Digital Twin konnte nicht gestartet werden."},
        {"Python of the D5X environment not found", "Python der DTC (5X)-Umgebung nicht gefunden"},
        {"Folder of the digital twin not found", "Ordner des Digital Twin nicht gefunden"},
        {"The waste bin does not have enough room for this print. Print anyway?", "Der Abfallbehälter reicht für diesen Druck nicht. Trotzdem drucken?"},
        {"Not every spool is sufficient for this print. Print anyway?", "Nicht jede Spule reicht für diesen Druck. Trotzdem drucken?"},
        {"Spools", "Spulen"},
        {"The printer is nearly full. Delete the %d oldest G-code files (%.0f MB)? The newest %d stay.", "Auf dem Drucker wird der Platz knapp. Die %d ältesten G-Code-Dateien löschen (%.0f MB)? Die neuesten %d bleiben."},
        {"Print", "Drucken"},
        {"Queue", "Hinten anstellen"},
        {"%s was uploaded, but queueing was not confirmed. Check the queue on the printer first.", "%s wurde hochgeladen, das Einreihen ist aber nicht bestätigt. Bitte erst die Warteschlange am Drucker prüfen."},
        {"The printer does not answer. This print is queued and waits until you start it.", "Der Drucker antwortet nicht. Dieser Druck wird hinten angestellt und wartet, bis du ihn startest."},
        {"Upload only", "Nur hochladen"},
        {"Tools", "Werkzeuge"},
        {"colours", "Farben"},
        {"pen", "Stift"},
        {"empty", "leer"},
        {"Time-lapse", "Zeitraffer"},
        {"Calibrate for this print", "Für diesen Druck kalibrieren"},
        {"otherwise automatically every 7 days", "sonst automatisch alle 7 Tage"},
        {"The printer is printing. This print is queued and waits until you start it.", "Der Drucker druckt gerade. Dieser Druck wird hinten angestellt und wartet, bis du ihn startest."},
        {"Old G-code files", "Alte G-Code-Dateien"},
        {"needs", "braucht"},
        {"Spool check", "Spulenprüfung"},
        {"Asking the printer for the spools ...", "Der Drucker wird nach den Spulen gefragt ..."},
        {"on the spool", "auf der Spule"},
        {"remaining weight unknown", "Restgewicht unbekannt"},
        {"NOT ENOUGH", "REICHT NICHT"},
        {"very tight", "sehr knapp"},
        {"needed", "benötigt"},
        {"free", "frei"},
        {"This plate", "Diese Platte"},
        {"changes", "Wechsel"},
        // hub page (web view)
        {"The printer hub cannot be shown: the web view (Microsoft Edge WebView2) is not available.",
         "Die Druckerzentrale kann nicht angezeigt werden: Die Webansicht (Microsoft Edge WebView2) ist nicht verfügbar."},
        {"The page of the printer hub is missing", "Die Seite der Druckerzentrale fehlt"},
        {"The page of the printer hub does not answer.", "Die Seite der Druckerzentrale antwortet nicht."},
        {"No printer address. Please set it in the connection settings.",
         "Keine Druckeradresse eingetragen. Bitte in den Verbindungseinstellungen eintragen."},
        {"This request is not allowed.", "Diese Anfrage ist nicht erlaubt."},
        {"Too many requests at once.", "Zu viele Anfragen gleichzeitig."},
        {"Printer not reachable", "Drucker nicht erreichbar"},
        {"The printer does not answer in time", "Der Drucker antwortet nicht rechtzeitig"},
        {"This printer is not in the list.", "Dieser Drucker ist nicht in der Liste."},
        {"Another action is still running.", "Es läuft noch eine andere Aktion."},
        {"The file was sent to the printer.", "Die Datei wurde an den Drucker gesendet."},
        {"Sending the file failed", "Senden der Datei fehlgeschlagen"},
        {"The Toolheads tab is not available.", "Der Reiter „Toolheads“ ist nicht verfügbar."},
        {"The setting could not be stored.", "Die Einstellung konnte nicht gespeichert werden."},
        // tab "Zeichnen" (DrawPanel)
        {"Draw", "Zeichnen"},
        {"The drawing page is missing", "Die Seite zum Zeichnen fehlt"},
        {"The drawing page cannot be shown: the web view (Microsoft Edge WebView2) is not available.",
         "Die Seite zum Zeichnen kann nicht angezeigt werden: Die Webansicht (Microsoft Edge WebView2) ist nicht verfügbar."},
        {"Save G-code", "G-Code speichern"},
        {"No printer address is set.", "Es ist keine Druckeradresse eingetragen."},
        {"The printer address is invalid.", "Die Druckeradresse ist ungültig."},
        {"Please wait, the printer is still busy.", "Bitte warten, der Drucker ist noch beschäftigt."},
        {"Send the drawing to the printer and start it?", "Zeichnung an den Drucker senden und starten?"},
        {"The printer fetches the pen (T5) and draws.", "Der Drucker holt den Stift (T5) und zeichnet."},
{"Printer", "Drucker"},
{"File", "Datei"},
{"Tool", "Werkzeug"},
{"Pen (T5)", "Stift (T5)"},
{"Estimated time", "Geschätzte Zeit"},
{"about", "ca."},
{"Address", "Adresse"},
{"Start drawing", "Zeichnen starten"},
{"Cancel", "Abbrechen"},
{"Import a picture", "Bild importieren"},
{"The picture could not be read.", "Das Bild konnte nicht gelesen werden."},
        {"Sent and started", "Gesendet und gestartet"},
        {"The printer is busy: the drawing waits in the queue and does not start by itself.",
         "Der Drucker ist beschäftigt: Die Zeichnung steht in der Warteschlange und startet nicht von selbst."},
        {"The printer did not start the drawing.", "Der Drucker hat die Zeichnung nicht gestartet."},
        {"The printer is busy with something else, it was left alone.",
         "Der Drucker macht gerade etwas anderes, daran wurde nichts geändert."},
        {"The printer did not answer the command.", "Der Drucker hat den Befehl nicht beantwortet."},
        {"The printer did not accept the drawing", "Der Drucker hat die Zeichnung nicht angenommen"},
        {"G-code saved", "G-Code gespeichert"},
        {"The G-code could not be saved.", "Der G-Code konnte nicht gespeichert werden."},
        // hub tab
        {"Printer hub", "Druckerzentrale"},
        {"Connect", "Verbinden"},
        {"Disconnect", "Trennen"},
        {"Connection...", "Verbindung …"},
        {"Anteach assistant", "Anteach-Assistent"},
        {"Open Mainsail", "Mainsail öffnen"},
        {"Print job", "Druckauftrag"},
        {"Print plate", "Platte drucken"},
        {"Print file...", "Datei drucken …"},
        {"Print file", "Datei drucken"},
        {"Pause", "Pause"},
        {"Resume", "Fortsetzen"},
        {"Cancel print", "Druck abbrechen"},
        {"Messages", "Meldungen"},
        {"Temperatures", "Temperaturen"},
        {"Bed inner zone", "Bett innen"},
        {"Bed outer zone", "Bett außen"},
        {"Chamber", "Kammer"},
        {"Motion and D5X state", "Bewegung und Druckerzustand"},
        {"Digital twin and Obico", "Digitaler Zwilling und Obico"},
        {"Really cancel the running print?", "Laufenden Druck wirklich abbrechen?"},
        {"No printer address in the printer preset. Please set it with \"Connection...\".",
         "Im Druckerprofil ist keine Druckeradresse eingetragen. Bitte unter „Verbindung …“ eintragen."},
        {"The printer is not connected.", "Der Drucker ist nicht verbunden."},
        {"A print is already running.", "Es läuft bereits ein Druck."},
        {"not present", "nicht vorhanden"},
        {"off", "aus"},
        {"on", "an"},
        {"yes", "ja"},
        {"no", "nein"},
        {"no printer address", "keine Druckeradresse"},
        {"not connected", "nicht verbunden"},
        {"connecting...", "verbinde …"},
        {"connected", "verbunden"},
        {"connection lost, retrying", "Verbindung verloren, neuer Versuch"},
        {"No camera in Moonraker's webcam list", "Keine Kamera in Moonrakers Webcam-Liste"},
        {"Printer not connected", "Drucker nicht verbunden"},
        {"Printer not connected.", "Drucker nicht verbunden."},
        {"No print job", "Kein Druckauftrag"},
        {"standby", "bereit"},
        {"printing", "druckt"},
        {"paused", "pausiert"},
        {"complete", "fertig"},
        {"cancelled", "abgebrochen"},
        {"error", "Fehler"},
        {"upload", "Hochladen"},
        {"(in head)", "(im Kopf)"},
        {"d5x_kinematics not reported (no D5X firmware?)", "d5x_kinematics fehlt (keine DTC (5X)-Firmware?)"},
        {"Tool", "Werkzeug"},
        {"Dry run", "Trockenlauf"},
        {"Tilt mode", "Kippmodus"},
        {"Homed", "Referenziert"},
        {"Twin service", "Zwilling-Dienst"},
        {"online", "erreichbar"},
        {"offline", "nicht erreichbar"},
        {"Obico (local) evaluates both cameras on the printer PC;\nno subscription, no cloud.",
         "Obico (lokal) wertet beide Kameras auf dem Drucker-PC aus;\nkein Abo, keine Cloud."},
        {"Connected", "Verbunden"},
        {"Not connected", "Nicht verbunden"},
        {"No camera", "Keine Kamera"},
        {"Web view not available. Stream:", "Webansicht nicht verfügbar. Stream:"},
        // anteach
        {"Anteach assistant - INDX docks and prime station", "Anteach-Assistent – INDX-Docks und Prime-Station"},
        {"Purge (waste)", "Abfall (Prime)"},
        {"Wiper start", "Wischer Anfang"},
        {"Wiper end", "Wischer Ende"},
        {"Calibration point", "Kalibrierpunkt"},
        {"ok", "ok"},
        {"ok (rule)", "ok (Regel)"},
        {"blocked", "gesperrt"},
        {"Safety and dry run", "Sicherheit & Trockenlauf"},
        {"Homing", "Referenzfahrt"},
        {"Head 0 deg, bed in park pose", "Kopf 0°, Bett in Parkpose"},
        {"Docks T0-T3 / T6-T9", "Docks T0–T3 / T6–T9"},
        {"Prime station: purge", "Prime-Station: Abfall"},
        {"Prime station: silicone wiper", "Prime-Station: Silikonwischer"},
        {"Tool offsets", "Werkzeugversätze"},
        {"Check all points", "Prüfung aller Punkte"},
        {"Save", "Speichern"},
        {"All moves run in dry run (no heating, no extrusion) at 20 mm/s at most (docking and jogging 5 mm/s). "
         "Every target and every 10 mm of the way are checked in the digital twin before anything is sent. "
         "Keep the emergency stop within reach.",
         "Alle Bewegungen laufen im Trockenlauf (keine Heizung, keine Extrusion) mit höchstens 20 mm/s (Andocken und "
         "Tippen 5 mm/s). Jedes Ziel und alle 10 mm des Weges werden vor dem Senden im Digitalen Zwilling geprüft. "
         "Not-Aus in Reichweite halten."},
        {"Home the printer at the printer (Mainsail or display) with the hand on the emergency stop. "
         "The assistant does not home by itself, it only checks.",
         "Referenzfahrt am Drucker (Mainsail oder Display) mit der Hand am Not-Aus ausführen. Der Assistent "
         "referenziert nicht selbst, er prüft nur."},
        {"Park the bed (D5X_PARK_BED) and set the head to 0 deg at the printer (tilt mode off). The assistant only checks.",
         "Bett am Drucker in die Parkpose fahren (D5X_PARK_BED), Kopf 0°, Kippmodus aus. Der Assistent prüft nur."},
        {"Move the head straight along Y to the dock (bed in park pose), dock slowly, centre the nozzle tip on the mark with "
         "the jog buttons and take over the position. Retract before going to the next dock.",
         "Kopf gerade in Y-Richtung zum Dock fahren (Bett in Parkpose), langsam andocken, Düsenspitze mit den Tipptasten mittig "
         "über die Markierung setzen und Position übernehmen. Vor dem nächsten Dock zurückziehen."},
        {"Enter the coordinates of the purge position (waste chute) or take the placeholder, move there, correct with the "
         "jog buttons and take over the position.",
         "Koordinaten der Abfallposition eingeben oder den Platzhalter nehmen, hinfahren, mit den Tipptasten korrigieren "
         "und Position übernehmen."},
        {"Teach start and end of the silicone wiper stroke (coordinates or anteach).",
         "Anfang und Ende des Wischwegs am Silikonwischer einlernen (Koordinaten oder Anteach)."},
        {"Move to the reference mark, align the nozzle of the mounted tool and take it over for this tool. Change the tool "
         "at the printer and repeat for every tool. Offsets are relative to the reference tool T0.",
         "Referenzmarke anfahren, Düse des eingesetzten Werkzeugs ausrichten und für dieses Werkzeug übernehmen. Werkzeug "
         "am Drucker wechseln und für jedes Werkzeug wiederholen. Versätze gelten relativ zum Bezugswerkzeug T0."},
        {"Checks every point (taught, else nominal) in the digital twin without moving.",
         "Prüft jeden Punkt (eingelernt, sonst Sollwert) im Digitalen Zwilling, ohne zu fahren."},
        {"Save the points as d5x_anteach.json and send them to Klipper as SAVE_VARIABLE (read by the macros T0-T3 / T6-T9 "
         "and _PRIME_STATION).",
         "Punkte als d5x_anteach.json speichern und als SAVE_VARIABLE an Klipper senden (gelesen von den Makros T0–T3 / T6–T9 "
         "und _PRIME_STATION)."},
        {"Machine description (I1) not readable, built-in values used", "Maschinenbeschreibung (I1) nicht lesbar, eingebaute Werte verwendet"},
        {"Data file", "Datendatei"},
        {"A move is running - please wait until it has finished.", "Eine Bewegung läuft – bitte warten, bis sie beendet ist."},
        {"Dry run: no heating, no extrusion - max. 20 mm/s - twin check before every move - emergency stop ready",
         "Trockenlauf: keine Heizung, keine Extrusion · max. 20 mm/s · Zwillingsprüfung vor jeder Bewegung · Not-Aus bereit"},
        {"Point", "Punkt"},
        {"Nominal X / Y / Z", "Soll X / Y / Z"},
        {"Taught X / Y / Z", "Ist X / Y / Z"},
        {"Twin", "Zwilling"},
        {"twin", "Zwilling"},
        {"Coordinates X / Y / Z", "Koordinaten X / Y / Z"},
        {"Set as nominal", "Als Sollwert setzen"},
        {"Move (dry run, twin-checked)", "Fahren (Trockenlauf, im Zwilling geprüft)"},
        {"Step width (mm)", "Schrittweite (mm)"},
        {"Move to approach point", "Anfahren"},
        {"Dock / lower slowly", "Andocken / absenken"},
        {"Dock slowly", "Langsam andocken"},
        {"Lower slowly", "Langsam absenken"},
        {"Retract", "Zurückziehen"},
        {"Take over position", "Position übernehmen"},
        {"Take over for mounted tool", "Für eingesetztes Werkzeug übernehmen"},
        {"Switch dry run on", "Trockenlauf einschalten"},
        {"Save (JSON)", "Speichern (JSON)"},
        {"Export...", "Exportieren …"},
        {"Send to printer (SAVE_VARIABLE)", "An Drucker senden (SAVE_VARIABLE)"},
        {"Values go to d5x_anteach.json and to Klipper (SAVE_VARIABLE); I1 is not changed.",
         "Werte gehen in d5x_anteach.json und an Klipper (SAVE_VARIABLE); I1 wird nicht verändert."},
        {"Close", "Schließen"},
        {"< Back", "< Zurück"},
        {"Next >", "Weiter >"},
        {"not taught", "nicht eingelernt"},
        {"reference", "Bezug"},
        {"not measured", "nicht gemessen"},
        {"offset", "Versatz"},
        {"printer not connected", "Drucker nicht verbunden"},
        {"Klipper not ready", "Klipper nicht bereit"},
        {"a print is running", "ein Druck läuft"},
        {"dry run is off", "Trockenlauf ist aus"},
        {"a heater is on", "eine Heizung ist an"},
        {"twin service offline", "Zwilling-Dienst nicht erreichbar"},
        {"not homed", "nicht referenziert"},
        {"bed or head not at 0 deg", "Bett oder Kopf nicht auf 0°"},
        {"Printer connected", "Drucker verbunden"},
        {"Klipper ready", "Klipper bereit"},
        {"No print running", "Kein Druck aktiv"},
        {"Dry run on (D5X_DRY_RUN)", "Trockenlauf an (D5X_DRY_RUN)"},
        {"All heaters off", "Alle Heizungen aus"},
        {"Twin service online", "Zwilling-Dienst erreichbar"},
        {"Bed in park pose, head 0 deg, tilt mode off", "Bett in Parkpose, Kopf 0°, Kippmodus aus"},
        {"File", "Datei"},
        {"Taught points", "Eingelernte Punkte"},
        {"Klipper variables", "Klipper-Variablen"},
        {"Please wait, an action is still running.", "Bitte warten, eine Aktion läuft noch."},
        {"sent", "gesendet"},
        {"twin checks", "Zwillingsprüfungen"},
        {"outside the print volume", "außerhalb des Bauraums"},
        {"dock contact", "Dockkontakt"},
        {"nothing to do (already there)", "nichts zu tun (schon dort)"},
        {"REFUSED, nothing was sent", "ABGELEHNT, nichts gesendet"},
        {"Select a point and connect the printer first.", "Zuerst einen Punkt wählen und den Drucker verbinden."},
        {"approach", "anfahren"},
        {"seat", "andocken/absenken"},
        {"retract", "zurückziehen"},
        {"jog", "Tippen"},
        {"read position", "Position lesen"},
        {"Position could not be read", "Position konnte nicht gelesen werden"},
        {"No tool reported by the printer.", "Der Drucker meldet kein Werkzeug."},
        {"taken over at the calibration point", "am Kalibrierpunkt übernommen"},
        {"The position is %.1f mm away from the nominal value. Take it over anyway?",
         "Die Position liegt %.1f mm vom Sollwert entfernt. Trotzdem übernehmen?"},
        {"taken over", "übernommen"},
        {"twin check", "Zwillingsprüfung"},
        {"allowed", "zulässig"},
        {"Saving failed", "Speichern fehlgeschlagen"},
        {"Saved", "Gespeichert"},
        {"Exported", "Exportiert"},
        {"Nothing taught yet.", "Noch nichts eingelernt."},
        {"Send %d values to Klipper (SAVE_VARIABLE)? They replace the placeholders of the macros.",
         "%d Werte an Klipper senden (SAVE_VARIABLE)? Sie ersetzen die Platzhalter der Makros."},
        {"Klipper variables saved", "Klipper-Variablen gespeichert"},
        {"Please enter numbers (decimal point).", "Bitte Zahlen eingeben (Dezimalpunkt)."},
        {"nominal set to", "Sollwert gesetzt auf"},
        {"check it in the twin by moving there", "Prüfung im Zwilling beim Anfahren"},
        {"Dry run is on", "Trockenlauf ist an"},
        {"Dry run could not be switched on", "Trockenlauf konnte nicht eingeschaltet werden"},
    };
    return t;
}

bool german()
{
    if (const char *env = std::getenv("D5X_HUB_LANG"); env != nullptr && *env != '\0')
        return std::strncmp(env, "de", 2) == 0;
    try {
        return GUI::wxGetApp().current_language_code_safe().StartsWith("de");
    } catch (...) {
        return false;
    }
}

wxString tr(const char *english)
{
    if (german()) {
        const auto &t  = german_table();
        auto        it = t.find(english);
        if (it != t.end())
            return wxString::FromUTF8(it->second);
    }
    return wxString::FromUTF8(english);
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
