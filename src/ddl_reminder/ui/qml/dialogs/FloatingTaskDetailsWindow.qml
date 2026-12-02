import QtQuick
import QtQuick.Controls.Basic

ApplicationWindow {
    id: root
    objectName: "floatingTaskDetailsWindow"
    title: "DDL Reminder · 任务详情"
    transientParent: null
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    visible: false
    color: "transparent"
    property bool movedByUser: false
    width: 568
    height: Math.ceil(Math.max(
        taskEditor.visible ? taskEditor.implicitHeight : taskDetail.implicitHeight,
        confirmation.visible ? confirmation.implicitHeight : 0
    )) + 48

    function showTask(taskId) {
        movedByUser = false
        confirmation.close()
        taskEditor.close()
        if (!taskDetail.openForTask(taskId))
            return
        floatingWindowController.centerTaskWindow(root)
        show()
        raise()
        requestActivate()
    }

    function showError(title, message) {
        confirmation.ask(title, message, "知道了", false, null)
    }

    function moveWindow() {
        movedByUser = true
        startSystemMove()
    }

    function hideWhenFinished() {
        // Details close before the edit dialog opens in the same click.
        Qt.callLater(function() {
            if (!taskDetail.visible && !taskEditor.visible && !confirmation.visible)
                root.hide()
        })
    }

    onHeightChanged: {
        if (visible && !movedByUser)
            floatingWindowController.centerTaskWindow(root)
    }
    onClosing: {
        taskDetail.close()
        taskEditor.close()
        confirmation.close()
    }

    TaskDetailDialog {
        id: taskDetail
        // The native window already isolates these dialogs from the main UI.
        dim: false
        descriptionHeightLimit: 190
        closePolicy: Popup.CloseOnEscape
        onClosed: root.hideWhenFinished()
        onEditRequested: function(details) { taskEditor.openForTask(details) }
        onDeleteRequested: function(taskId, taskTitle) {
            confirmation.ask(
                "删除任务",
                "确定永久删除“" + taskTitle + "”吗？此操作无法撤销。",
                "删除", true,
                function() {
                    if (appController.deleteTask(taskId))
                        taskDetail.close()
                }
            )
        }
    }
    DragHandler {
        // The background's parent is the popup item, including its padding and buttons.
        parent: taskDetail.background.parent
        enabled: taskDetail.visible && !confirmation.visible
        target: null
        acceptedButtons: Qt.LeftButton
        dragThreshold: 3
        grabPermissions: PointerHandler.CanTakeOverFromAnything
        cursorShape: active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        onActiveChanged: {
            if (active)
                root.moveWindow()
        }
    }
    TaskEditorDialog {
        id: taskEditor
        dim: false
        titleDragEnabled: true
        onMoveRequested: root.moveWindow()
        onClosed: root.hideWhenFinished()
    }
    ConfirmDialog {
        id: confirmation
        dim: false
        onClosed: root.hideWhenFinished()
    }
}
