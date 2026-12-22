"""The Export Fusion bundle command: file dialog, progress dialog with cancel, and the messages to the user."""
import json
import os
import traceback

from .common import log
from .export import UnhealthyDesign, export_file
from .zipwriter import BundleLimitError

COMMAND_ID = "FusionBundleExportCommand"
_handlers = []
_SETTINGS = os.path.join(os.path.expanduser("~"), ".fusion-bundle-export.json")


def _last_folder():
    try:
        with open(_SETTINGS, encoding="utf-8") as f:
            return json.load(f).get("last_folder", "")
    except (OSError, ValueError):
        return ""


def _remember_folder(path):
    try:
        with open(_SETTINGS, "w", encoding="utf-8") as f:
            json.dump({"last_folder": os.path.dirname(path)}, f)
    except OSError:
        pass


def _ask_path(ui, design_name):
    dialog = ui.createFileDialog()
    dialog.title = "Export Fusion bundle"
    dialog.filter = "Fusion bundle (*.fusion-bundle)"
    dialog.isMultiSelectEnabled = False
    folder = _last_folder()
    if folder:
        dialog.initialDirectory = folder
    dialog.initialFilename = design_name + ".fusion-bundle"
    import adsk.core
    if dialog.showSave() != adsk.core.DialogResults.DialogOK:
        return None
    return dialog.filename


def _run_export(app, ui):
    import adsk.core
    import adsk.fusion
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        ui.messageBox("Open a Fusion design first.")
        return
    path = _ask_path(ui, design.parentDocument.name)
    if not path:
        return
    _remember_folder(path)
    dialog = ui.createProgressDialog()
    dialog.isBackgroundTranslucent = False
    shown = []

    def progress(done, total, label):
        if not shown:
            dialog.show("Export Fusion bundle", "Item %v of %m", 0, max(total, 1))
            shown.append(True)
        dialog.progressValue = done
        dialog.message = "%d of %d  %s" % (done + 1, total, label)
        adsk.doEvents()
        return not dialog.wasCancelled

    try:
        complete = export_file(design, path, progress, app.version)
    except UnhealthyDesign as err:
        ui.messageBox(str(err))
        return
    except BundleLimitError as err:
        ui.messageBox("The bundle is too large for the converter, so no file was written: " + str(err))
        return
    finally:
        if shown:
            dialog.hide()
    note = "" if complete else "\nThe export was stopped. The bundle is incomplete and the converter refuses it."
    if design.parentDocument.isModified:
        note += "\nFusion shows the design as changed. Close it without saving."
    ui.messageBox("Exported to " + path + note)




def start():
    import adsk.core
    app = adsk.core.Application.get()
    ui = app.userInterface
    definition = ui.commandDefinitions.itemById(COMMAND_ID)
    if definition is None:
        definition = ui.commandDefinitions.addButtonDefinition(
            COMMAND_ID, "Export Fusion bundle", "Writes the active design to a fusion-bundle/1 file.", "")

    class OnCreated(adsk.core.CommandCreatedEventHandler):
        def notify(self, args):
            class OnExecute(adsk.core.CommandEventHandler):
                def notify(self, eargs):
                    try:
                        _run_export(app, ui)
                    except Exception:  # pylint: disable=broad-exception-caught
                        log.exception("Export failed")
                        ui.messageBox("Export failed:\n" + traceback.format_exc())

            handler = OnExecute()
            _handlers.append(handler)
            args.command.execute.add(handler)

    created = OnCreated()
    _handlers.append(created)
    definition.commandCreated.add(created)
    panel = ui.allToolbarPanels.itemById("SolidScriptsAddinsPanel")
    if panel.controls.itemById(COMMAND_ID) is None:
        panel.controls.addCommand(definition)


def stop():
    import adsk.core
    ui = adsk.core.Application.get().userInterface
    panel = ui.allToolbarPanels.itemById("SolidScriptsAddinsPanel")
    control = panel.controls.itemById(COMMAND_ID)
    if control:
        control.deleteMe()
    definition = ui.commandDefinitions.itemById(COMMAND_ID)
    if definition:
        definition.deleteMe()
    _handlers.clear()
