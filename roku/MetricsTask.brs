sub init()
    m.top.functionName = "fetchMetrics"
end sub

sub fetchMetrics()
    result = {ok: false}
    port = CreateObject("roMessagePort")
    transfer = CreateObject("roUrlTransfer")
    transfer.SetPort(port)
    transfer.SetCertificatesFile("pkg:/certs/dashboard-ca.pem")
    transfer.EnablePeerVerification(true)
    transfer.EnableHostVerification(true)
    transfer.SetUrl("https://192.0.2.10:8443/metrics")
    transfer.AddHeader("Accept", "application/json")
    if transfer.AsyncGetToString()
        event = wait(5000, port)
        if type(event) = "roUrlEvent"
            if event.GetResponseCode() = 200
                text = event.GetString()
                if len(text) <= 65536
                    data = ParseJson(text)
                    if validMetrics(data)
                        if not validContent(data.content) then data.content = {state: "invalid", classes: [], assignments: [], message: "", source_updated_at: invalid}
                        result = {ok: true, data: data}
                    end if
                end if
            end if
        else
            transfer.AsyncCancel()
        end if
    end if
    m.top.result = result
end sub

function validContent(data as dynamic) as boolean
    if type(data) <> "roAssociativeArray" then return false
    if type(data.state) <> "String" and type(data.state) <> "roString" then return false
    if type(data.message) <> "String" and type(data.message) <> "roString" then return false
    if type(data.classes) <> "roArray" or type(data.assignments) <> "roArray" then return false
    if data.classes.count() > 30 or data.assignments.count() > 30 then return false
    if data.source_updated_at <> invalid
        if type(data.source_updated_at) <> "String" and type(data.source_updated_at) <> "roString" then return false
    end if
    for each item in data.classes
        if type(item) <> "roAssociativeArray" then return false
        for each key in ["course", "schedule"]
            if type(item[key]) <> "String" and type(item[key]) <> "roString" then return false
        end for
    end for
    for each item in data.assignments
        if type(item) <> "roAssociativeArray" then return false
        for each key in ["course", "title", "due", "status"]
            if type(item[key]) <> "String" and type(item[key]) <> "roString" then return false
        end for
    end for
    return true
end function

function isNumber(value as dynamic) as boolean
    kind = type(value)
    return kind = "Integer" or kind = "LongInteger" or kind = "Float" or kind = "Double" or kind = "roInt" or kind = "roFloat" or kind = "roDouble" or kind = "roLongInteger"
end function

function validPercent(value as dynamic) as boolean
    if not isNumber(value) then return false
    return value >= 0 and value <= 100
end function

function validMetrics(data as dynamic) as boolean
    if type(data) <> "roAssociativeArray" then return false
    if data.schema_version <> 1 then return false
    if type(data.updated_at) <> "String" and type(data.updated_at) <> "roString" then return false
    if len(data.updated_at) < 19 or len(data.updated_at) > 40 then return false
    if data.cpu_percent <> invalid
        if not validPercent(data.cpu_percent) then return false
    end if
    if type(data.ram) <> "roAssociativeArray" then return false
    if type(data.disk) <> "roAssociativeArray" then return false
    if not validPercent(data.ram.percent) then return false
    if not validPercent(data.disk.percent) then return false
    if not isNumber(data.uptime_seconds) then return false
    if data.uptime_seconds < 0 then return false
    if type(data.services) <> "roAssociativeArray" then return false
    for each key in ["home_assistant", "docker", "hermes_gateway"]
        state = data.services[key]
        if type(state) <> "String" and type(state) <> "roString" then return false
        if len(state) > 24 then return false
    end for
    return true
end function
