Get-WinEvent -FilterHashtable @{LogName='System'; Id=1,42,107,506,507; StartTime=(Get-Date).AddMinutes(-40)} -ErrorAction SilentlyContinue | Where-Object ProviderName -match 'Power' | Select-Object -First 12 TimeCreated,Id
Get-Process VBoxHeadless | Select-Object Id,PriorityClass,CPU
(Get-CimInstance Win32_Battery).BatteryStatus
powercfg /requests
