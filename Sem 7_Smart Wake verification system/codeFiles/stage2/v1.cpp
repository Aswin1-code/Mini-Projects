#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <MyLD2410.h>

// ============================================================
// STAGE 2.1
// LD2410C RADAR OBSERVATION LAB
//
// ESP32 DevKit V1
// MyLD2410 v1.2.8
//
// IMPORTANT:
// This sketch does NOT:
//   - change thresholds
//   - change gates
//   - change range
//   - change resolution
//   - run auto-thresholds
//   - reset the radar
//   - reboot the radar
//   - change enhanced/basic mode
//
// It only READS and DISPLAYS the existing radar data.
// ============================================================


// ============================================================
// PIN CONFIGURATION
// ============================================================

#define RADAR_RX_PIN   16    // ESP32 RX <- LD2410C TX
#define RADAR_TX_PIN   17    // ESP32 TX -> LD2410C RX
#define RADAR_OUT_PIN  34    // LD2410C OUT -> ESP32 GPIO34


// ============================================================
// RADAR
// ============================================================

#define RADAR_BAUD_RATE 256000

HardwareSerial radarSerial(2);

MyLD2410 radar(radarSerial);


// ============================================================
// WIFI ACCESS POINT
// ============================================================

const char* AP_SSID     = "LD2410C-LAB";
const char* AP_PASSWORD = "12345678";

WebServer server(80);


// ============================================================
// RADAR DATA
// ============================================================

struct RadarData
{
    bool connected;

    byte targetState;
    String targetStateText;

    bool presenceDetected;
    bool movingDetected;
    bool stationaryDetected;

    unsigned long detectedDistance;

    unsigned long movingDistance;
    byte movingSignal;

    unsigned long stationaryDistance;
    byte stationarySignal;

    bool outState;

    unsigned long frameCount;
    unsigned long timestamp;

    bool enhancedMode;

    byte resolution;
    unsigned long rangeCm;
    byte noOneWindow;

    byte maxMovingGate;
    byte maxStationaryGate;

    byte movingGateSignal[9];
    byte stationaryGateSignal[9];
};

RadarData data;


// ============================================================
// TIMING
// ============================================================

unsigned long lastSerialPrint = 0;

const unsigned long SERIAL_PRINT_INTERVAL = 500;


// ============================================================
// TARGET STATE TEXT
// ============================================================

String targetStateText(byte state)
{
    switch (state)
    {
        case 0:
            return "NO TARGET";

        case 1:
            return "MOVING";

        case 2:
            return "STATIONARY";

        case 3:
            return "MOVING + STATIONARY";

        case 4:
            return "AUTO THRESHOLD IN PROGRESS";

        case 5:
            return "AUTO THRESHOLD SUCCESS";

        case 6:
            return "AUTO THRESHOLD FAILED";

        case 255:
            return "INVALID";

        default:
            return "UNKNOWN";
    }
}


// ============================================================
// UPDATE RADAR DATA
// ============================================================

void updateRadarData()
{
    // --------------------------------------------------------
    // Digital OUT
    // --------------------------------------------------------

    data.outState = digitalRead(RADAR_OUT_PIN);


    // --------------------------------------------------------
    // Radar status
    // --------------------------------------------------------

    data.connected = true;

    data.targetState = radar.getStatus();

    data.targetStateText =
        targetStateText(data.targetState);


    // --------------------------------------------------------
    // Presence
    // --------------------------------------------------------

    data.presenceDetected =
        radar.presenceDetected();


    // --------------------------------------------------------
    // Moving target
    // --------------------------------------------------------

    data.movingDetected =
        radar.movingTargetDetected();

    data.movingDistance =
        radar.movingTargetDistance();

    data.movingSignal =
        radar.movingTargetSignal();


    // --------------------------------------------------------
    // Stationary target
    // --------------------------------------------------------

    data.stationaryDetected =
        radar.stationaryTargetDetected();

    data.stationaryDistance =
        radar.stationaryTargetDistance();

    data.stationarySignal =
        radar.stationaryTargetSignal();


    // --------------------------------------------------------
    // General
    // --------------------------------------------------------

    data.detectedDistance =
        radar.detectedDistance();

    data.frameCount =
        radar.getFrameCount();

    data.timestamp =
        radar.getTimestamp();


    // --------------------------------------------------------
    // Existing radar mode
    //
    // READ ONLY.
    // We do NOT call enhancedMode(true).
    // --------------------------------------------------------

    data.enhancedMode =
        radar.inEnhancedMode();


    // --------------------------------------------------------
    // Existing configuration
    //
    // These are READ operations.
    // --------------------------------------------------------

    data.resolution =
        radar.getResolution();

    data.rangeCm =
        radar.getRange_cm();

    data.noOneWindow =
        radar.getNoOneWindow();

    data.maxMovingGate =
        radar.getMaxMovingGate();

    data.maxStationaryGate =
        radar.getMaxStationaryGate();


    // --------------------------------------------------------
    // Gate signals
    //
    // ValuesArray contains:
    //
    //     byte values[9];
    //     byte N;
    //
    // Therefore we access:
    //
    //     signals.values[i]
    //
    // NOT:
    //
    //     signals[i]
    // --------------------------------------------------------

    for (int i = 0; i < 9; i++)
    {
        data.movingGateSignal[i] = 0;
        data.stationaryGateSignal[i] = 0;
    }


    if (data.enhancedMode)
    {
        const MyLD2410::ValuesArray& movingSignals =
            radar.getMovingSignals();

        const MyLD2410::ValuesArray& stationarySignals =
            radar.getStationarySignals();


        // ValuesArray.N represents the last valid index.
        byte maxMovingIndex = movingSignals.N;

        byte maxStationaryIndex =
            stationarySignals.N;


        if (maxMovingIndex > 8)
            maxMovingIndex = 8;

        if (maxStationaryIndex > 8)
            maxStationaryIndex = 8;


        for (byte i = 0; i <= maxMovingIndex; i++)
        {
            data.movingGateSignal[i] =
                movingSignals.values[i];
        }


        for (byte i = 0; i <= maxStationaryIndex; i++)
        {
            data.stationaryGateSignal[i] =
                stationarySignals.values[i];
        }
    }
}


// ============================================================
// SERIAL MONITOR
// ============================================================

void printRadarData()
{
    Serial.println();
    Serial.println("==================================================");
    Serial.println("             LD2410C RADAR LAB");
    Serial.println("             STAGE 2.1 OBSERVATION");
    Serial.println("==================================================");


    // --------------------------------------------------------
    // Connection
    // --------------------------------------------------------

    Serial.print("Radar Communication : ");

    Serial.println(
        data.connected
        ? "CONNECTED"
        : "DISCONNECTED"
    );


    // --------------------------------------------------------
    // Target
    // --------------------------------------------------------

    Serial.print("Target State         : ");
    Serial.println(data.targetStateText);

    Serial.print("Presence Detected    : ");

    Serial.println(
        data.presenceDetected
        ? "YES"
        : "NO"
    );


    // --------------------------------------------------------
    // Moving
    // --------------------------------------------------------

    Serial.println();
    Serial.println("--- MOVING TARGET ---");

    Serial.print("Moving Detected      : ");

    Serial.println(
        data.movingDetected
        ? "YES"
        : "NO"
    );

    Serial.print("Moving Distance      : ");
    Serial.print(data.movingDistance);
    Serial.println(" cm");

    Serial.print("Moving Signal        : ");
    Serial.print(data.movingSignal);
    Serial.println(" / 100");


    // --------------------------------------------------------
    // Stationary
    // --------------------------------------------------------

    Serial.println();
    Serial.println("--- STATIONARY TARGET ---");

    Serial.print("Stationary Detected  : ");

    Serial.println(
        data.stationaryDetected
        ? "YES"
        : "NO"
    );

    Serial.print("Stationary Distance  : ");
    Serial.print(data.stationaryDistance);
    Serial.println(" cm");

    Serial.print("Stationary Signal    : ");
    Serial.print(data.stationarySignal);
    Serial.println(" / 100");


    // --------------------------------------------------------
    // General
    // --------------------------------------------------------

    Serial.println();
    Serial.println("--- GENERAL ---");

    Serial.print("Detected Distance    : ");
    Serial.print(data.detectedDistance);
    Serial.println(" cm");

    Serial.print("Resolution           : ");
    Serial.print(data.resolution);
    Serial.println(" cm");

    Serial.print("Maximum Range        : ");
    Serial.print(data.rangeCm);
    Serial.println(" cm");

    Serial.print("No-One Window        : ");
    Serial.print(data.noOneWindow);
    Serial.println(" s");


    // --------------------------------------------------------
    // Digital OUT
    // --------------------------------------------------------

    Serial.println();
    Serial.println("--- DIGITAL OUT ---");

    Serial.print("OUT GPIO34           : ");

    Serial.println(
        data.outState
        ? "HIGH"
        : "LOW"
    );


    // --------------------------------------------------------
    // Radar mode
    // --------------------------------------------------------

    Serial.println();
    Serial.println("--- RADAR MODE ---");

    Serial.print("Enhanced Mode        : ");

    Serial.println(
        data.enhancedMode
        ? "YES"
        : "NO"
    );


    // --------------------------------------------------------
    // Gate signals
    // --------------------------------------------------------

    Serial.println();
    Serial.println("--- GATE SIGNALS ---");

    Serial.println(
        "Gate | Motion | Stationary"
    );

    Serial.println(
        "---------------------------"
    );

    for (int i = 0; i < 9; i++)
    {
        Serial.print("  ");
        Serial.print(i + 1);

        Serial.print("  |   ");

        Serial.print(
            data.movingGateSignal[i]
        );

        Serial.print("   |     ");

        Serial.println(
            data.stationaryGateSignal[i]
        );
    }


    // --------------------------------------------------------
    // Frame
    // --------------------------------------------------------

    Serial.println();

    Serial.print("Frame Count          : ");
    Serial.println(data.frameCount);

    Serial.print("Radar Timestamp      : ");
    Serial.print(data.timestamp);
    Serial.println(" ms");


    Serial.println(
        "=================================================="
    );
}


// ============================================================
// JSON DATA
// ============================================================

void handleData()
{
    String json = "{";


    json += "\"connected\":";
    json += data.connected ? "true" : "false";
    json += ",";


    json += "\"targetState\":\"";
    json += data.targetStateText;
    json += "\",";
    

    json += "\"presence\":";
    json += data.presenceDetected ? "true" : "false";
    json += ",";


    json += "\"movingDetected\":";
    json += data.movingDetected ? "true" : "false";
    json += ",";


    json += "\"stationaryDetected\":";
    json += data.stationaryDetected ? "true" : "false";
    json += ",";


    json += "\"detectedDistance\":";
    json += String(data.detectedDistance);
    json += ",";


    json += "\"movingDistance\":";
    json += String(data.movingDistance);
    json += ",";


    json += "\"movingSignal\":";
    json += String(data.movingSignal);
    json += ",";


    json += "\"stationaryDistance\":";
    json += String(data.stationaryDistance);
    json += ",";


    json += "\"stationarySignal\":";
    json += String(data.stationarySignal);
    json += ",";


    json += "\"out\":";
    json += data.outState ? "true" : "false";
    json += ",";


    json += "\"frame\":";
    json += String(data.frameCount);
    json += ",";


    json += "\"timestamp\":";
    json += String(data.timestamp);
    json += ",";


    json += "\"enhanced\":";
    json += data.enhancedMode ? "true" : "false";
    json += ",";


    json += "\"resolution\":";
    json += String(data.resolution);
    json += ",";


    json += "\"range\":";
    json += String(data.rangeCm);
    json += ",";


    json += "\"noOneWindow\":";
    json += String(data.noOneWindow);
    json += ",";


    json += "\"maxMovingGate\":";
    json += String(data.maxMovingGate);
    json += ",";


    json += "\"maxStationaryGate\":";
    json += String(data.maxStationaryGate);
    json += ",";


    // --------------------------------------------------------
    // Moving gates
    // --------------------------------------------------------

    json += "\"movingGates\":[";

    for (int i = 0; i < 9; i++)
    {
        json += String(
            data.movingGateSignal[i]
        );

        if (i < 8)
            json += ",";
    }

    json += "],";


    // --------------------------------------------------------
    // Stationary gates
    // --------------------------------------------------------

    json += "\"stationaryGates\":[";

    for (int i = 0; i < 9; i++)
    {
        json += String(
            data.stationaryGateSignal[i]
        );

        if (i < 8)
            json += ",";
    }

    json += "]";


    json += "}";


    server.send(
        200,
        "application/json",
        json
    );
}


// ============================================================
// WEB DASHBOARD
// ============================================================

const char MAIN_PAGE[] PROGMEM = R"rawliteral(

<!DOCTYPE html>

<html>

<head>

<meta name="viewport"
      content="width=device-width, initial-scale=1">

<title>LD2410C Radar Lab</title>

<style>

body
{
    margin: 0;

    padding: 0;

    background: #07111f;

    color: #e8eef7;

    font-family:
        Arial,
        Helvetica,
        sans-serif;
}


.container
{
    max-width: 1000px;

    margin: auto;

    padding: 20px;
}


.header
{
    background: #0d1b2d;

    border: 1px solid #233750;

    border-radius: 12px;

    padding: 20px;

    margin-bottom: 18px;
}


.header h1
{
    margin: 0 0 6px 0;

    font-size: 25px;
}


.header p
{
    margin: 0;

    color: #91a4bb;
}


.status
{
    margin-top: 15px;

    display: inline-block;

    padding: 7px 12px;

    border-radius: 20px;

    background: #102a1d;

    color: #65e39b;

    font-size: 14px;
}


.grid
{
    display: grid;

    grid-template-columns:
        repeat(
            auto-fit,
            minmax(220px, 1fr)
        );

    gap: 14px;
}


.card
{
    background: #0d1b2d;

    border: 1px solid #233750;

    border-radius: 12px;

    padding: 18px;
}


.card h2
{
    margin-top: 0;

    font-size: 15px;

    color: #91a4bb;

    text-transform: uppercase;

    letter-spacing: 1px;
}


.big
{
    font-size: 25px;

    font-weight: bold;

    margin-top: 8px;
}


.value
{
    font-size: 18px;

    margin: 7px 0;
}


.label
{
    color: #91a4bb;
}


.gates
{
    display: grid;

    grid-template-columns:
        repeat(
            auto-fit,
            minmax(180px, 1fr)
        );

    gap: 10px;

    margin-top: 12px;
}


.gate
{
    background: #091625;

    border: 1px solid #1d3047;

    border-radius: 8px;

    padding: 12px;
}


.bar
{
    width: 100%;

    height: 8px;

    background: #17283d;

    border-radius: 5px;

    margin-top: 7px;

    overflow: hidden;
}


.fill
{
    height: 100%;

    background: #5c9ded;

    border-radius: 5px;

    transition: width 0.2s;
}


.footer
{
    margin-top: 18px;

    color: #64788f;

    font-size: 13px;

    text-align: center;
}

</style>

</head>


<body>

<div class="container">


<div class="header">

<h1>
LD2410C RADAR LAB
</h1>

<p>
Stage 2 • Phase 2.1 • Raw Radar Observation
</p>

<div
    class="status"
    id="connection">

CONNECTING...

</div>

</div>



<div class="grid">


<!-- TARGET -->

<div class="card">

<h2>
Target State
</h2>

<div
    class="big"
    id="targetState">

--

</div>

<div class="value">

<span class="label">
Presence:
</span>

<span id="presence">
--
</span>

</div>

</div>



<!-- MOVING -->

<div class="card">

<h2>
Moving Target
</h2>

<div class="value">

<span class="label">
Distance:
</span>

<span id="movingDistance">
--
</span>

cm

</div>

<div class="value">

<span class="label">
Signal:
</span>

<span id="movingSignal">
--
</span>

/ 100

</div>

</div>



<!-- STATIONARY -->

<div class="card">

<h2>
Stationary Target
</h2>

<div class="value">

<span class="label">
Distance:
</span>

<span id="stationaryDistance">
--
</span>

cm

</div>

<div class="value">

<span class="label">
Signal:
</span>

<span id="stationarySignal">
--
</span>

/ 100

</div>

</div>



<!-- GENERAL -->

<div class="card">

<h2>
Radar Information
</h2>

<div class="value">

<span class="label">
Detected Distance:
</span>

<span id="detectedDistance">
--
</span>

cm

</div>


<div class="value">

<span class="label">
Resolution:
</span>

<span id="resolution">
--
</span>

cm

</div>


<div class="value">

<span class="label">
Maximum Range:
</span>

<span id="range">
--
</span>

cm

</div>


<div class="value">

<span class="label">
No-One Window:
</span>

<span id="noOneWindow">
--
</span>

s

</div>

</div>



<!-- DIGITAL OUT -->

<div class="card">

<h2>
Digital OUT
</h2>

<div
    class="big"
    id="outState">

--

</div>

</div>



<!-- SENSOR STATUS -->

<div class="card">

<h2>
Sensor Status
</h2>

<div class="value">

<span class="label">
Moving:
</span>

<span id="movingDetected">
--
</span>

</div>


<div class="value">

<span class="label">
Stationary:
</span>

<span id="stationaryDetected">
--
</span>

</div>


<div class="value">

<span class="label">
Enhanced Mode:
</span>

<span id="enhanced">
--
</span>

</div>

</div>

</div>



<!-- GATES -->

<div
    class="card"
    style="margin-top:14px">

<h2>
Gate Signal Observation
</h2>

<div
    class="gates"
    id="gates">

Loading...

</div>

</div>



<div class="footer">

Frame:
<span id="frame">
--
</span>

&nbsp; | &nbsp;

Radar timestamp:
<span id="timestamp">
--
</span>

ms

</div>


</div>



<script>


function setText(id, value)
{
    document.getElementById(id).textContent =
        value;
}


function yesNo(value)
{
    return value ? "YES" : "NO";
}


function loadData()
{

    fetch("/data")

    .then(
        response => response.json()
    )

    .then(
        d =>
        {

            // Connection

            setText(
                "connection",

                d.connected
                ? "● RADAR CONNECTED"
                : "● RADAR DISCONNECTED"
            );


            // Target

            setText(
                "targetState",
                d.targetState
            );


            setText(
                "presence",
                yesNo(d.presence)
            );


            // Moving

            setText(
                "movingDistance",
                d.movingDistance
            );


            setText(
                "movingSignal",
                d.movingSignal
            );


            // Stationary

            setText(
                "stationaryDistance",
                d.stationaryDistance
            );


            setText(
                "stationarySignal",
                d.stationarySignal
            );


            // General

            setText(
                "detectedDistance",
                d.detectedDistance
            );


            setText(
                "resolution",
                d.resolution
            );


            setText(
                "range",
                d.range
            );


            setText(
                "noOneWindow",
                d.noOneWindow
            );


            // OUT

            setText(
                "outState",

                d.out
                ? "HIGH"
                : "LOW"
            );


            // Status

            setText(
                "movingDetected",

                yesNo(
                    d.movingDetected
                )
            );


            setText(
                "stationaryDetected",

                yesNo(
                    d.stationaryDetected
                )
            );


            setText(
                "enhanced",

                yesNo(
                    d.enhanced
                )
            );


            // Frame

            setText(
                "frame",
                d.frame
            );


            setText(
                "timestamp",
                d.timestamp
            );


            // Gates

            let html = "";


            for(
                let i = 0;
                i < 9;
                i++
            )
            {

                let moving =
                    d.movingGates[i];


                let stationary =
                    d.stationaryGates[i];


                html +=

                '<div class="gate">' +

                    '<b>Gate ' +
                    (i + 1) +
                    '</b>' +


                    '<div style="margin-top:8px">' +

                        '<span class="label">' +

                        'Motion: ' +

                        '</span>' +

                        moving +

                        '/100' +

                    '</div>' +


                    '<div class="bar">' +

                        '<div class="fill" ' +

                        'style="width:' +
                        moving +
                        '%">' +

                        '</div>' +

                    '</div>' +


                    '<div style="margin-top:10px">' +

                        '<span class="label">' +

                        'Stationary: ' +

                        '</span>' +

                        stationary +

                        '/100' +

                    '</div>' +


                    '<div class="bar">' +

                        '<div class="fill" ' +

                        'style="width:' +
                        stationary +
                        '%">' +

                        '</div>' +

                    '</div>' +

                '</div>';

            }


            document.getElementById(
                "gates"
            ).innerHTML = html;

        }
    )

    .catch(
        error =>
        {

            setText(
                "connection",
                "● DASHBOARD CONNECTION ERROR"
            );

        }
    );

}


// Refresh every 500 ms

setInterval(
    loadData,
    500
);


// First load

loadData();


</script>


</body>

</html>

)rawliteral";


// ============================================================
// WEB ROOT
// ============================================================

void handleRoot()
{
    server.send(
        200,
        "text/html",
        MAIN_PAGE
    );
}


// ============================================================
// WIFI
// ============================================================

void startWiFi()
{
    WiFi.mode(WIFI_AP);

    WiFi.softAP(
        AP_SSID,
        AP_PASSWORD
    );


    IPAddress ip =
        WiFi.softAPIP();


    Serial.println();

    Serial.println(
        "=================================================="
    );

    Serial.println(
        "             WIFI ACCESS POINT"
    );

    Serial.println(
        "=================================================="
    );


    Serial.print("SSID       : ");
    Serial.println(AP_SSID);


    Serial.print("Password   : ");
    Serial.println(AP_PASSWORD);


    Serial.print("Dashboard  : http://");
    Serial.println(ip);


    Serial.println(
        "=================================================="
    );
}


// ============================================================
// SETUP
// ============================================================

void setup()
{
    Serial.begin(115200);

    delay(1000);


    Serial.println();

    Serial.println(
        "##################################################"
    );

    Serial.println(
        "#        LD2410C RADAR OBSERVATION LAB           #"
    );

    Serial.println(
        "#              STAGE 2.1                         #"
    );

    Serial.println(
        "##################################################"
    );


    // --------------------------------------------------------
    // OUT
    // --------------------------------------------------------

    pinMode(
        RADAR_OUT_PIN,
        INPUT
    );


    // --------------------------------------------------------
    // Radar UART
    // --------------------------------------------------------

    radarSerial.begin(
        RADAR_BAUD_RATE,
        SERIAL_8N1,
        RADAR_RX_PIN,
        RADAR_TX_PIN
    );


    delay(300);


    // --------------------------------------------------------
    // Radar communication
    // --------------------------------------------------------

    Serial.println();

    Serial.println(
        "Checking LD2410C communication..."
    );


    if (!radar.begin())
    {
        Serial.println();

        Serial.println(
            "ERROR: LD2410C communication failed!"
        );

        Serial.println(
            "Check wiring:"
        );

        Serial.println(
            "  LD2410C TX -> ESP32 GPIO16"
        );

        Serial.println(
            "  LD2410C RX -> ESP32 GPIO17"
        );

        Serial.println(
            "  LD2410C OUT -> ESP32 GPIO34"
        );

        Serial.println(
            "  LD2410C VCC -> 5V"
        );

        Serial.println(
            "  LD2410C GND -> GND"
        );
    }
    else
    {
        Serial.println();

        Serial.println(
            "LD2410C communication OK!"
        );


        // ----------------------------------------------------
        // IMPORTANT:
        //
        // We DO NOT call:
        //
        //     radar.enhancedMode(true);
        //
        // because that would modify the radar mode.
        //
        // We only observe the existing mode.
        // ----------------------------------------------------

        Serial.print(
            "Existing radar mode: "
        );

        if (radar.inEnhancedMode())
        {
            Serial.println(
                "ENHANCED"
            );
        }
        else if (radar.inBasicMode())
        {
            Serial.println(
                "BASIC"
            );
        }
        else
        {
            Serial.println(
                "CONFIG / UNKNOWN"
            );
        }


        // ----------------------------------------------------
        // These are READ/REQUEST operations only.
        //
        // They retrieve the existing configuration.
        // They do NOT set new thresholds.
        // ----------------------------------------------------

        radar.requestParameters();

        delay(100);

        radar.requestResolution();

        delay(100);

        radar.requestFirmware();

        delay(100);
    }


    // --------------------------------------------------------
    // WiFi AP
    // --------------------------------------------------------

    startWiFi();


    // --------------------------------------------------------
    // Web server
    // --------------------------------------------------------

    server.on(
        "/",
        handleRoot
    );


    server.on(
        "/data",
        handleData
    );


    server.begin();


    Serial.println(
        "Web server started."
    );


    Serial.println();

    Serial.println(
        "=============================================="
    );

    Serial.println(
        "STAGE 2.1 READY"
    );

    Serial.println(
        "Observe first. Design algorithm later."
    );

    Serial.println(
        "=============================================="
    );
}


// ============================================================
// LOOP
// ============================================================

void loop()
{
    // --------------------------------------------------------
    // Continuously process LD2410C frames
    // --------------------------------------------------------

    MyLD2410::Response response =
        radar.check();


    // --------------------------------------------------------
    // New radar data
    // --------------------------------------------------------

    if (response == MyLD2410::DATA)
    {
        updateRadarData();


        if (
            millis() - lastSerialPrint
            >= SERIAL_PRINT_INTERVAL
        )
        {
            lastSerialPrint =
                millis();

            printRadarData();
        }
    }


    // --------------------------------------------------------
    // Web server
    // --------------------------------------------------------

    server.handleClient();
}