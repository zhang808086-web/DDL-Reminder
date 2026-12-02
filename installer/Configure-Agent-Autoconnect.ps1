param(
    [Parameter(Mandatory=$true)][string]$McpExecutable,
    [switch]$ConnectOnly
)
$ErrorActionPreference = 'Stop'
# An old v0.3.1 action may still point to this script during an upgrade.
if ($ConnectOnly) { return }
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$taskName = "DDL Reminder Agent Connect $sid"
$service = New-Object -ComObject 'Schedule.Service'
$service.Connect()
$folder = $service.GetFolder('\')
try {
    $existing = $folder.GetTask($taskName)
} catch [System.IO.FileNotFoundException] {
    return
}
if ($existing.Definition.RegistrationInfo.Description -ne 'DDL Reminder per-user MCP auto-connect') { return }
$background = Join-Path (Split-Path -Parent $McpExecutable) 'DDL-Reminder-Agent-Setup.exe'
$action = $existing.Definition.Actions.Item(1)
if ($action.Path -ne $background -and -not ([string]$action.Arguments).Contains('"' + $McpExecutable + '"')) { return }
$folder.DeleteTask($taskName, 0)
