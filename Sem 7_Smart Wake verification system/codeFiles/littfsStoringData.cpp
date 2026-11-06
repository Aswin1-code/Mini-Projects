#include <WiFi.h>
#include <WebServer.h>
#include <LittleFS.h>

// =====================================================
// 1. HARDWARE CONFIGURATION
// =====================================================

#define LDR_PIN 35

// LM393 digital output logic
// LOW  = DARK
// HIGH = BRIGHT

#define LDR_DARK_STATE LOW

// =====================================================
// 2. WIFI CONFIGURATION
// =====================================================

const char* AP_SSID = "ESP32_LDR_Dashboard";
const char* AP_PASSWORD = "LDRdashboard123";

// =====================================================
// 3. SERVER AND FLASH STORAGE
// =====================================================

WebServer server(80);

const char* LOG_FILE = "/ldr_log.csv";

bool currentState = LOW;
bool previousState = LOW;

unsigned long bootStartMillis = 0;
unsigned long lastSensorReadMillis = 0;

const unsigned long SENSOR_INTERVAL_MS = 1000;

unsigned long recordCount = 0;

// =====================================================
// 4. DASHBOARD HTML
// =====================================================

const char dashboardHTML[] PROGMEM = R"rawliteral(

<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8">

<meta name="viewport"
content="width=device-width, initial-scale=1.0">

<title>ESP32 LDR Dashboard</title>

<style>

* {
    box-sizing: border-box;
}

body {
    font-family: Arial, sans-serif;
    background: #101827;
    color: white;
    margin: 0;
    padding: 20px;
}

.container {
    max-width: 700px;
    margin: auto;
}

h1 {
    text-align: center;
    color: #38bdf8;
}

.subtitle {
    text-align: center;
    color: #94a3b8;
}

.card {
    background: #1e293b;
    padding: 25px;
    margin: 20px 0;
    border-radius: 15px;
    text-align: center;
}

.status {
    font-size: 42px;
    font-weight: bold;
    margin: 20px;
}

.dark {
    color: #38bdf8;
}

.bright {
    color: #facc15;
}

.info {
    font-size: 17px;
    color: #cbd5e1;
}

button {
    padding: 14px 22px;
    margin: 10px;
    border: none;
    border-radius: 8px;
    font-size: 16px;
    cursor: pointer;
}

.download {
    background: #22c55e;
    color: white;
}

.clear {
    background: #ef4444;
    color: white;
}

button:hover {
    opacity: 0.85;
}

.footer {
    text-align: center;
    color: #64748b;
    margin-top: 25px;
}

</style>

</head>

<body>

<div class="container">

<h1>ESP32 LDR Dashboard</h1>

<p class="subtitle">
Real-Time Light / Dark Monitoring
</p>

<div class="card">

<h2>Current Sensor Condition</h2>

<div id="status" class="status">
CONNECTING...
</div>

<p class="info" id="logic">
Digital Logic: --
</p>

<p class="info" id="timestamp">
Uptime: --
</p>

<p class="info" id="connection">
Connection: Connecting...
</p>

</div>

<div class="card">

<h2>Flash Storage</h2>

<p class="info">
Stored Records:
<span id="records">--</span>
</p>

<a href="/download">

<button class="download">
Download CSV
</button>

</a>

<br>

<button class="clear" onclick="clearData()">
Clear Stored Data
</button>

</div>

<div class="footer">

ESP32 Embedded Data Logger

</div>

</div>

<script>

async function updateDashboard() {

    try {

        const response = await fetch('/api/status');

        if (!response.ok) {
            throw new Error("Server response error");
        }

        const data = await response.json();

        const statusElement = document.getElementById('status');

        statusElement.innerText = data.condition;

        statusElement.className =
            'status ' + data.condition.toLowerCase();

        document.getElementById('logic').innerText =
            'Digital Logic: ' + data.state;

        document.getElementById('timestamp').innerText =
            'Uptime: ' + data.uptime_ms + ' ms';

        document.getElementById('records').innerText =
            data.records;

        document.getElementById('connection').innerText =
            'Connection: ESP32 Connected';

    }

    catch(error) {

        document.getElementById('status').innerText =
            'DISCONNECTED';

        document.getElementById('connection').innerText =
            'Connection: ESP32 Unavailable';

    }

}

async function clearData() {

    const confirmation = confirm(
        'Are you sure you want to delete all stored LDR records?'
    );

    if (!confirmation) {
        return;
    }

    try {

        const response = await fetch('/clear', {
            method: 'POST'
        });

        const message = await response.text();

        alert(message);

        updateDashboard();

    }

    catch(error) {

        alert('Unable to clear stored data');

    }

}

// Update dashboard every 500 ms

setInterval(updateDashboard, 500);

updateDashboard();

</script>

</body>

</html>

)rawliteral";

// =====================================================
// 5. GET LIGHT CONDITION
// =====================================================

String getCondition(int state) {

    if (state == LDR_DARK_STATE) {

        return "DARK";

    }

    return "BRIGHT";

}

// =====================================================
// 6. COUNT EXISTING CSV RECORDS
// =====================================================

unsigned long countRecords() {

    File file = LittleFS.open(LOG_FILE, "r");

    if (!file) {

        return 0;

    }

    unsigned long count = 0;

    // Skip CSV header

    if (file.available()) {

        file.readStringUntil('\n');

    }

    while (file.available()) {

        String line = file.readStringUntil('\n');

        if (line.length() > 0) {

            count++;

        }

    }

    file.close();

    return count;

}

// =====================================================
// 7. SAVE SENSOR DATA TO ESP32 FLASH
// =====================================================

void logSensorState(int state) {

    File file = LittleFS.open(LOG_FILE, "a");

    if (!file) {

        Serial.println("ERROR: Cannot open CSV file");

        return;

    }

    unsigned long timestamp =
        millis() - bootStartMillis;

    String condition = getCondition(state);

    file.print(timestamp);

    file.print(",");

    file.print(state);

    file.print(",");

    file.println(condition);

    file.close();

    recordCount++;

    Serial.print("Saved: ");

    Serial.print(timestamp);

    Serial.print(" ms | ");

    Serial.print(state);

    Serial.print(" | ");

    Serial.println(condition);

}

// =====================================================
// 8. DASHBOARD HOME PAGE
// =====================================================

void handleRoot() {

    server.send_P(
        200,
        "text/html",
        dashboardHTML
    );

}

// =====================================================
// 9. LIVE SENSOR STATUS API
// =====================================================

void handleStatus() {

    currentState = digitalRead(LDR_PIN);

    unsigned long uptime =
        millis() - bootStartMillis;

    String condition = getCondition(currentState);

    String json = "{";

    json += "\"state\":";

    json += String(currentState);

    json += ",\"condition\":\"";

    json += condition;

    json += "\"";

    json += ",\"uptime_ms\":";

    json += String(uptime);

    json += ",\"records\":";

    json += String(recordCount);

    json += "}";

    server.send(
        200,
        "application/json",
        json
    );

}

// =====================================================
// 10. DOWNLOAD STORED CSV DATA
// =====================================================

void handleDownload() {

    if (!LittleFS.exists(LOG_FILE)) {

        server.send(
            404,
            "text/plain",
            "No stored data available"
        );

        return;

    }

    File file = LittleFS.open(LOG_FILE, "r");

    if (!file) {

        server.send(
            500,
            "text/plain",
            "Unable to open CSV file"
        );

        return;

    }

    server.sendHeader(
        "Content-Disposition",
        "attachment; filename=ldr_data.csv"
    );

    server.streamFile(
        file,
        "text/csv"
    );

    file.close();

}

// =====================================================
// 11. CLEAR STORED CSV DATA
// =====================================================

void handleClear() {

    File file = LittleFS.open(LOG_FILE, "w");

    if (!file) {

        server.send(
            500,
            "text/plain",
            "Unable to clear data"
        );

        return;

    }

    file.println(
        "Timestamp_ms,Digital_State,Condition"
    );

    file.close();

    recordCount = 0;

    server.send(
        200,
        "text/plain",
        "Stored data cleared successfully"
    );

}

// =====================================================
// 12. SETUP
// =====================================================

void setup() {

    Serial.begin(115200);

    pinMode(LDR_PIN, INPUT);

    bootStartMillis = millis();

    // -----------------------------------------------
    // Initialize LittleFS
    // -----------------------------------------------

    if (!LittleFS.begin()) {

        Serial.println(
            "ERROR: LittleFS initialization failed"
        );

        Serial.println(
            "Flash data was NOT automatically formatted"
        );

        while (true) {

            delay(1000);

        }

    }

    Serial.println("LittleFS initialized successfully");

    // -----------------------------------------------
    // Create CSV file if it does not exist
    // -----------------------------------------------

    if (!LittleFS.exists(LOG_FILE)) {

        File file = LittleFS.open(LOG_FILE, "w");

        if (!file) {

            Serial.println(
                "ERROR: CSV file creation failed"
            );

            while (true) {

                delay(1000);

            }

        }

        file.println(
            "Timestamp_ms,Digital_State,Condition"
        );

        file.close();

    }

    // -----------------------------------------------
    // Load previously stored record count
    // -----------------------------------------------

    recordCount = countRecords();

    Serial.print("Previous records: ");

    Serial.println(recordCount);

    // -----------------------------------------------
    // Read initial LDR state
    // -----------------------------------------------

    currentState = digitalRead(LDR_PIN);

    previousState = currentState;

    // Save initial sensor condition

    logSensorState(currentState);

    // -----------------------------------------------
    // Start Wi-Fi Access Point
    // -----------------------------------------------

    WiFi.mode(WIFI_AP);

    WiFi.softAP(
        AP_SSID,
        AP_PASSWORD
    );

    Serial.println();

    Serial.println(
        "ESP32 LDR Dashboard Started"
    );

    Serial.print("WiFi SSID: ");

    Serial.println(AP_SSID);

    Serial.print("WiFi Password: ");

    Serial.println(AP_PASSWORD);

    Serial.print("Dashboard IP: ");

    Serial.println(WiFi.softAPIP());

    // -----------------------------------------------
    // Configure Web Server Routes
    // -----------------------------------------------

    server.on(
        "/",
        HTTP_GET,
        handleRoot
    );

    server.on(
        "/api/status",
        HTTP_GET,
        handleStatus
    );

    server.on(
        "/download",
        HTTP_GET,
        handleDownload
    );

    server.on(
        "/clear",
        HTTP_POST,
        handleClear
    );

    // -----------------------------------------------
    // Start HTTP Server
    // -----------------------------------------------

    server.begin();

    Serial.println("HTTP Server Started");

}

// =====================================================
// 13. MAIN LOOP
// =====================================================

void loop() {

    // Process browser requests

    server.handleClient();

    unsigned long currentMillis = millis();

    // -----------------------------------------------
    // Read and store LDR every 1 second
    // -----------------------------------------------

    if (currentMillis - lastSensorReadMillis >=
        SENSOR_INTERVAL_MS) {

        lastSensorReadMillis = currentMillis;

        currentState = digitalRead(LDR_PIN);

        // Save EVERY reading, even if the state
        // remains unchanged

        logSensorState(currentState);

        // Update previous state for reference

        previousState = currentState;

    }

}