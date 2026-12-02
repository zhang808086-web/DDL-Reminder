import os
from datetime import date, datetime, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, QPoint, QPointF, QRect, QMetaObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtWidgets import QApplication

from ddl_reminder.application.task_service import TaskService
from ddl_reminder.infrastructure.in_memory_task_repository import InMemoryTaskRepository
from ddl_reminder.ui.app_controller import AppController
from ddl_reminder.ui.floating_window_controller import FloatingWindowController
from ddl_reminder.ui.qml_resources import qml_path
from ddl_reminder.ui.update_controller import UpdateController


def _find_visual_child(item: QQuickItem, object_name: str):
    for child in item.childItems():
        if child.objectName() == object_name:
            return child
        found = _find_visual_child(child, object_name)
        if found is not None:
            return found
    return None


def test_main_qml_loads_with_required_shell_objects_and_root_api():
    application = QApplication.instance() or QApplication([])
    service = TaskService(InMemoryTaskRepository())
    task = service.create_task(
        title="发布新版",
        description="验证 QML 安装包",
        deadline_date=date(2026, 10, 8),
        deadline_time=time(18, 30),
        now=datetime(2026, 10, 7, 12, 0),
    )
    completed_task = service.create_task(
        title="已完成任务",
        deadline_date=date(2026, 9, 1),
        deadline_time=time(9, 0),
        now=datetime(2026, 8, 30, 12, 0),
    )
    service.complete_task(completed_task.id, datetime(2026, 9, 1, 8, 0))
    controller = AppController(
        service,
        now_provider=lambda: datetime(2026, 10, 7, 12, 0),
        autostart_available=False,
    )
    class MemorySettings:
        def __init__(self):
            self.position = None

        def value(self, _key):
            return self.position

        def setValue(self, _key, value):
            self.position = QPoint(value)

    floating_controller = FloatingWindowController(
        settings=MemorySettings(),
        screen_geometry_provider=lambda _window: QRect(0, 0, 1920, 1080),
    )
    engine = QQmlApplicationEngine()
    updates = UpdateController()
    engine.rootContext().setContextProperty("appController", controller)
    engine.rootContext().setContextProperty("updateController", updates)
    engine.rootContext().setContextProperty(
        "floatingWindowController", floating_controller
    )

    warnings = []
    engine.warnings.connect(lambda messages: warnings.extend(messages))
    engine.load(str(qml_path("Main.qml")))
    application.processEvents()

    assert len(engine.rootObjects()) == 1, [warning.toString() for warning in warnings]
    assert warnings == []
    root = engine.rootObjects()[0]
    root.showMainWindow()
    application.processEvents()
    root.openSettings()
    application.processEvents()
    settings_dialog = root.findChild(QObject, "settingsDialog")
    assert settings_dialog.property("visible") is True
    settings_dialog.setProperty("visible", False)
    updates.updateAvailable.emit("999.0.0")
    application.processEvents()
    update_dialog = root.findChild(QObject, "updateDialog")
    assert update_dialog.property("visible") is True
    assert "999.0.0" in update_dialog.property("heading")
    update_dialog.setProperty("visible", False)
    assert warnings == []
    assert root.objectName() == "mainWindow"
    for name in ("sidebar", "searchField", "createTaskButton", "taskList"):
        assert root.findChild(QObject, name) is not None
    methods = {
        root.metaObject().method(index).name().data().decode()
        for index in range(root.metaObject().methodCount())
    }
    assert {
        "showMainWindow",
        "showFloatingWindow",
        "prepareToQuit",
        "openCreateDialog",
        "openTaskDetails",
        "openSettings",
    } <= methods

    expected_objects = (
        "taskEditorDialog",
        "taskDetailDialog",
        "settingsDialog",
        "confirmDialog",
        "floatingWindow",
    )
    objects = {name: root.findChild(QObject, name) for name in expected_objects}
    assert all(objects.values())

    sidebar = root.findChild(QObject, "sidebar")
    assert sidebar.property("width") == 238

    assert QMetaObject.invokeMethod(root, "openCreateDialog")
    application.processEvents()
    assert objects["taskEditorDialog"].property("visible") is True
    assert objects["taskEditorDialog"].property("x") == (
        root.property("width") - objects["taskEditorDialog"].property("width")
    ) / 2
    objects["taskEditorDialog"].setProperty("visible", False)

    root.openTaskDetails(task.id)
    application.processEvents()
    assert objects["taskDetailDialog"].property("visible") is True
    assert objects["taskDetailDialog"].property("x") == (
        root.property("width") - objects["taskDetailDialog"].property("width")
    ) / 2
    objects["taskDetailDialog"].setProperty("visible", False)

    controller.setFilter("completed")
    task_list = root.findChild(QObject, "taskList")
    QMetaObject.invokeMethod(task_list, "forceLayout")
    QTest.qWait(50)
    application.processEvents()
    assert task_list.property("count") == 1
    content_item = task_list.property("contentItem")
    task_card = _find_visual_child(content_item, "taskCard")
    status_chip = _find_visual_child(content_item, "taskStatusChip")
    completion_action = _find_visual_child(content_item, "completionAction")
    assert task_card.property("completed") is True
    assert status_chip.property("label") == "已完成"
    assert completion_action.property("visible") is False

    assert QMetaObject.invokeMethod(root, "showFloatingWindow")
    application.processEvents()
    assert objects["floatingWindow"].property("visible") is True

    drag_starts = (
        QPoint(230, 46),  # pin button
        QPoint(275, 46),  # close button
        QPoint(275, 130),  # task completion button
        QPoint(150, 250),  # empty surface below the cards
    )
    observed_dragging = []
    for start in drag_starts:
        QTest.mousePress(objects["floatingWindow"], Qt.LeftButton, Qt.NoModifier, start)
        QTest.mouseMove(objects["floatingWindow"], start + QPoint(-45, 45), 30)
        application.processEvents()
        observed_dragging.append(floating_controller.property("dragging"))
        QTest.mouseRelease(
            objects["floatingWindow"],
            Qt.LeftButton,
            Qt.NoModifier,
            start + QPoint(-45, 45),
        )
        application.processEvents()

    assert observed_dragging == [True, True, True, True]
    root.hide()
    objects["floatingWindow"].show()
    application.processEvents()
    QTest.mouseClick(objects["floatingWindow"], Qt.LeftButton, Qt.NoModifier, QPoint(110, 125))
    QTest.qWait(80)
    details_window = root.findChild(QObject, "floatingTaskDetailsWindow")
    assert details_window is not None and details_window.property("visible")
    assert not root.property("visible")
    assert details_window.property("x") == (1920 - details_window.property("width")) // 2
    assert details_window.property("y") == (1080 - details_window.property("height")) // 2
    detail = details_window.findChild(QObject, "taskDetailDialog")
    assert detail.property("taskTitle") == "发布新版"
    assert detail.property("visible")
    assert not detail.property("dim"), "The floating details must not darken the desktop around the panel"
    info = detail.findChild(QQuickItem, "detailInfoCard")
    start = info.mapToScene(QPointF(28, info.height() / 2)).toPoint()
    end = start + QPoint(5, 0)
    QTest.mousePress(details_window, Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(details_window, end, 30)
    QTest.mouseRelease(details_window, Qt.LeftButton, Qt.NoModifier, end)
    assert details_window.property("movedByUser"), "A short drag on the deadline card must move the window"
    # Offscreen Qt can deliver the gesture, but only the desktop moves the OS window.
    details_window.setPosition(420, 245)
    edit_button = details_window.findChild(QQuickItem, "editTaskButton")
    edit_center = edit_button.mapToScene(QPointF(edit_button.width() / 2, edit_button.height() / 2)).toPoint()
    details_window.setProperty("movedByUser", False)
    QTest.mousePress(details_window, Qt.LeftButton, Qt.NoModifier, edit_center)
    QTest.mouseMove(details_window, edit_center + QPoint(5, 0), 30)
    QTest.mouseRelease(details_window, Qt.LeftButton, Qt.NoModifier, edit_center + QPoint(5, 0))
    assert details_window.property("movedByUser")
    assert detail.property("visible"), "Dragging from a button must not activate the button"
    QTest.mouseClick(details_window, Qt.LeftButton, Qt.NoModifier, edit_center)
    QTest.qWait(80)
    editor = details_window.findChild(QObject, "taskEditorDialog")
    assert editor.property("visible") and editor.property("taskId") == task.id
    assert not editor.property("dim")
    assert details_window.position() == QPoint(420, 245)
    editor.findChild(QObject, "taskTitleField").setProperty("text", "悬浮窗修改")
    editor.save()
    QTest.qWait(80)
    assert service.get_task(task.id).title == "悬浮窗修改"
    assert not root.property("visible")
    assert not details_window.property("visible")
    assert warnings == []
    objects["floatingWindow"].setProperty("visible", False)
    root.close()
    updates.shutdown()
