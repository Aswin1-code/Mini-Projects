#include <Arduino.h>

#include <Wire.h>

#include <WiFi.h>

#include <WebServer.h>

#include <RTClib.h>

#include <Preferences.h>
#include <LittleFS.h>
#include <MyLD2410.h>



// ============================================================

//                    PIN CONFIGURATION

// ============================================================



const int I2C_SDA = 21;

const int I2C_SCL = 22;



const int BUZZER_PIN = 25;



// Dedicated alarm indicator LED removed.

// GPIO33 is now used by Stage 1 RESET button.



const int ALARM_OFF_PIN = 18;

// LM393 LDR module DIGITAL output is connected to GPIO35.
// GPIO35 is input-only on the classic ESP32 and is suitable for digital input.
// Actual module logic (corrected): HIGH = DARK, LOW = BRIGHT.
const int LDR_PIN = 35;

// LD2410C UART2
const int RADAR_RX_PIN = 16;
const int RADAR_TX_PIN = 17;
const int RADAR_OUT_PIN = 34;
const uint32_t RADAR_BAUD_RATE = 256000;
HardwareSerial radarSerial(2);
MyLD2410 radar(radarSerial);
bool radarReady = false;

// Stage 2: 60-minute radar verification session.
// Six consecutive valid 3-minute evaluations are required.
// One evaluation already in progress may finish after the 60-minute deadline.
const unsigned long STAGE2_SESSION_MS = 60UL * 60UL * 1000UL;
const uint8_t STAGE2_REQUIRED_CONSECUTIVE_PASSES = 6;
const unsigned long STAGE2_MIN_WAIT_MS = 3UL * 60UL * 1000UL;
const unsigned long STAGE2_MAX_WAIT_MS = 8UL * 60UL * 1000UL;
const unsigned long STAGE2_EVALUATION_MS = 3UL * 60UL * 1000UL;
const unsigned long STAGE2_SAMPLE_INTERVAL_MS = 1000UL;
const unsigned long STAGE2_INVALID_RECHECK_WAIT_MS = 30UL * 1000UL;
const uint32_t STAGE2_MIN_VALID_SAMPLES = 120; // At least 2 minutes of 1-second samples.
const unsigned long STAGE2_LATE_RECOVERY_WINDOW_MS = 10UL * 60UL * 1000UL;
const float STAGE2_MIN_PRESENCE_RATIO = 0.70f;
const float STAGE2_MIN_MOVING_RATIO = 0.10f;
const float STAGE2_MIN_STATIONARY_RATIO = 0.20f;
const uint16_t STAGE2_MIN_TRANSITIONS = 3;

// Stage 3 uses the same radar pass criteria as Stage 2, but spaces tests farther apart.
// Six 3-minute evaluations plus six randomized 10-15 minute waits can take up to 108 minutes,
// so the Stage 3 deadline is extended to 2 hours to make six consecutive passes achievable.
const unsigned long STAGE3_SESSION_MS = 120UL * 60UL * 1000UL;
const uint8_t STAGE3_REQUIRED_CONSECUTIVE_PASSES = 6;
const unsigned long STAGE3_MIN_WAIT_MS = 10UL * 60UL * 1000UL;
const unsigned long STAGE3_MAX_WAIT_MS = 15UL * 60UL * 1000UL;
const unsigned long STAGE3_EVALUATION_MS = 3UL * 60UL * 1000UL;

enum Stage2RadarState {
  STAGE2_INACTIVE,
  STAGE2_RANDOM_WAIT,
  STAGE2_EVALUATING,
  STAGE2_INVALID_RECHECK_WAIT
};

Stage2RadarState stage2State = STAGE2_INACTIVE;
unsigned long stage2SessionStartedMillis = 0;
unsigned long stage2StateStartedMillis = 0;
unsigned long stage2WaitDurationMs = 0;
unsigned long stage2EvaluationStartedMillis = 0;
unsigned long stage2LastSampleMillis = 0;
uint8_t stage2ConsecutivePasses = 0;
uint32_t stage2EvaluationNumber = 0;
bool stage2InvalidRecheckUsed = false;
bool stage2DeadlineEvaluationAllowed = false;
bool stage2LateRecoveryEligible = false;
uint32_t stage2SampleCount = 0;
uint32_t stage2PresenceSamples = 0;
uint32_t stage2MovingSamples = 0;
uint32_t stage2StationarySamples = 0;
uint32_t stage2BothSamples = 0;
uint16_t stage2Transitions = 0;
uint32_t stage2MovingEnergySum = 0;
uint32_t stage2StationaryEnergySum = 0;
uint8_t stage2MovingEnergyMax = 0;
uint8_t stage2StationaryEnergyMax = 0;
uint8_t stage2PreviousActivity = 0;
bool stage2HavePreviousActivity = false;
bool stage2LastPresence = false;
bool stage2LastMoving = false;
bool stage2LastStationary = false;

// Retain the most recent completed evaluation for dashboard display.
String stage2LastResult = "NOT RUN";
uint32_t stage2LastSampleCount = 0;
uint32_t stage2LastPresenceSamples = 0;
uint32_t stage2LastMovingSamples = 0;
uint32_t stage2LastStationarySamples = 0;
uint32_t stage2LastBothSamples = 0;
uint16_t stage2LastTransitions = 0;
float stage2LastPresenceRatio = 0.0f;
float stage2LastMovingRatio = 0.0f;
float stage2LastStationaryRatio = 0.0f;

enum Stage3RadarState {
  STAGE3_INACTIVE,
  STAGE3_RANDOM_WAIT,
  STAGE3_EVALUATING,
  STAGE3_INVALID_RECHECK_WAIT
};

Stage3RadarState stage3State = STAGE3_INACTIVE;
unsigned long stage3SessionStartedMillis = 0;
unsigned long stage3StateStartedMillis = 0;
unsigned long stage3WaitDurationMs = 0;
unsigned long stage3EvaluationStartedMillis = 0;
unsigned long stage3LastSampleMillis = 0;
uint8_t stage3ConsecutivePasses = 0;
uint32_t stage3EvaluationNumber = 0;
bool stage3InvalidRecheckUsed = false;
bool stage3DeadlineEvaluationAllowed = false;
String stage3LastResult = "WAITING FOR STAGE 2";




// ============================================================

//                    WIFI CONFIGURATION

// ============================================================



const char* ssid = "smartAlarm";

const char* password = "hello123";





// ============================================================

//                 ALARM STAGE CONFIGURATION

// ============================================================

//

// Modify these values whenever you want.

//

// Duration:

//     3UL * 60UL * 1000UL = 3 minutes

//

// Buzzer level:

//     0   = OFF

//     50  = low

//     128 = medium

//     255 = maximum

//

// Stage 4 duration is ignored because Stage 4

// continues indefinitely until the OFF switch is activated.

// ============================================================





// -------------------- ALARM PATTERN 1 --------------------

// First 3 minutes

//

// Pattern 1 = SINGLE

// HIGH -> 100 ms -> LOW -> 100 ms -> repeat



const unsigned long STAGE_1_DURATION_MS =

    3UL * 60UL * 1000UL;



const int STAGE_1_BUZZER_LEVEL =

    50;





// -------------------- ALARM PATTERN 2 --------------------

// Next 2 minutes

//

// Pattern 2 = DOUBLE

// HIGH -> 100 ms -> LOW -> 100 ms -> HIGH

// -> 300 ms -> LOW -> repeat



const unsigned long STAGE_2_DURATION_MS =

    2UL * 60UL * 1000UL;



const int STAGE_2_BUZZER_LEVEL =

    100;





// -------------------- ALARM PATTERN 3 --------------------

// From 5 minutes onward, until OFF is pressed

//

// Pattern 3 = TRIPLE / HATTRICK

// HIGH -> 100 ms -> LOW -> 100 ms -> HIGH

// -> 100 ms -> LOW -> 100 ms -> HIGH

// -> 300 ms -> LOW -> repeat

//

// Stage 3 duration is intentionally ignored.



const unsigned long STAGE_3_DURATION_MS =

    0;



const int STAGE_3_BUZZER_LEVEL =

    180;





// -------------------- LEGACY STAGE 4 --------------------

// Kept so the original configuration structure remains intact.

// It is not used by the new 3-pattern alarm.



const unsigned long STAGE_4_DURATION_MS =

    0;



const int STAGE_4_BUZZER_LEVEL =

    255;





// ============================================================

//                 BUZZER PATTERN CONFIGURATION

// ============================================================



const unsigned long BUZZER_SHORT_DELAY_MS = 100;

const unsigned long BUZZER_LONG_DELAY_MS  = 300;





// ============================================================

//                 STAGE 1 CONFIGURATION

// ============================================================

//

// Stage 1 starts when the physical Alarm OFF switch is activated.

// The switch only silences the current alarm; it does NOT prove

// that the user is awake.

//

// Stage 1 now uses:

//     3 LEDs

//     3 sequence buttons

//     ENTER

//     RESET

//



const int STAGE1_REQUIRED_CONSECUTIVE_SUCCESS = 5;



const int STAGE1_SEQUENCE_LENGTH = 4;



const unsigned long STAGE1_SEQUENCE_LED_ON_MS  = 700;

const unsigned long STAGE1_SEQUENCE_LED_OFF_MS = 300;



const unsigned long STAGE1_BACKGROUND_HIGH_MS = 200;

const unsigned long STAGE1_BACKGROUND_LOW_MS  = 2000;



// Delay between silencing the alarm and starting Stage 1.

const unsigned long ALARM_TO_STAGE1_DELAY_MS = 2000;



const unsigned long STAGE1_INACTIVITY_GRACE_MS = 5000;



const unsigned long STAGE1_FAST_ALERT_HIGH_MS = 120;

const unsigned long STAGE1_FAST_ALERT_LOW_MS  = 120;



const unsigned long STAGE1_WRONG_WARNING_ON_MS  = 500;

const unsigned long STAGE1_WRONG_WARNING_OFF_MS = 500;

const int STAGE1_WRONG_WARNING_FLASHES = 3;



const unsigned long STAGE1_SUCCESS_LED_DELAY_MS = 500;

const int STAGE1_SUCCESS_SWEEP_REPEATS = 2;





// ------------------------------------------------------------

// STAGE 1 PIN CONFIGURATION

// ------------------------------------------------------------

//

// LED1 -> GPIO26

// LED2 -> GPIO27

// LED3 -> GPIO32

//

// BTN1 -> GPIO13
//
// BTN2 -> GPIO14
//
// BTN3 -> GPIO19
//
// The three sequence buttons use INPUT_PULLUP:
//     released = HIGH
//     pressed  = LOW
//
// Button presses are detected as debounced LOW-going events by
// stage1ReadButtonPressed(). The existing Stage 1 sequence logic
// remains responsible for deciding when the corresponding LED is
// illuminated. Do not continuously mirror button levels onto the
// LEDs here: the same LEDs also display the generated sequence,
// wrong-answer warning, and success sweep.
//
// ENTER -> GPIO23

// RESET -> GPIO33

//

// Buzzer remains GPIO25.

// Alarm OFF remains GPIO18.

// DS3231 remains SDA 21 / SCL 22.

//

// LED4 and BTN4 have been removed.

// ------------------------------------------------------------



const int STAGE1_LED1_PIN = 26;

const int STAGE1_LED2_PIN = 27;

const int STAGE1_LED3_PIN = 32;



const int STAGE1_BTN1_PIN = 13;

const int STAGE1_BTN2_PIN = 14;

const int STAGE1_BTN3_PIN = 19;



const int STAGE1_ENTER_PIN = 23;

const int STAGE1_RESET_PIN = 33;



const int STAGE1_LED_PINS[3] = {

  STAGE1_LED1_PIN,

  STAGE1_LED2_PIN,

  STAGE1_LED3_PIN

};



const int STAGE1_BUTTON_PINS[3] = {

  STAGE1_BTN1_PIN,

  STAGE1_BTN2_PIN,

  STAGE1_BTN3_PIN

};



const unsigned long STAGE1_BUTTON_DEBOUNCE_MS = 50;





// ============================================================

//                 STAGE 1 STATE MACHINE

// ============================================================



enum Stage1State {

  STAGE1_IDLE,

  STAGE1_PLAYING_SEQUENCE,

  STAGE1_WAITING_INPUT,

  STAGE1_WRONG_WARNING,

  STAGE1_SUCCESS_SWEEP,

  STAGE1_COMPLETE

};



Stage1State stage1State = STAGE1_IDLE;



int stage1Sequence[STAGE1_SEQUENCE_LENGTH];

int stage1UserInput[STAGE1_SEQUENCE_LENGTH];



int stage1InputCount = 0;

int stage1ConsecutiveSuccess = 0;

int stage1Round = 0;

int stage1TotalFailures = 0;



int stage1PlaybackIndex = 0;

unsigned long stage1StateStartedMillis = 0;

unsigned long stage1InactivityStartedMillis = 0;



bool stage1FastAlert = false;

bool stage1BuzzerOn = false;

unsigned long stage1BuzzerChangedMillis = 0;

// Continuous 800 ms ON / 800 ms OFF warning while Stage 1 restarts after Stage 2/3 failure.
bool stage1FailureBeepActive = false;
bool stage1FailureBeepOn = false;
unsigned long stage1FailureBeepChangedMillis = 0;
const unsigned long STAGE1_FAILURE_BEEP_INTERVAL_MS = 800UL;



int stage1WarningFlashCount = 0;

bool stage1WarningLEDOn = false;



int stage1SweepIndex = 0;

int stage1SweepPosition = 0;

int stage1SweepRepeatCount = 0;



int stage1CurrentGlowingLED = -1;

bool stage1Complete = false;



// Short quiet transition between Alarm OFF and Stage 1.

bool stage1StartPending = false;

unsigned long stage1StartPendingMillis = 0;





// Button debounce state:

// index 0..2 = BTN1..BTN3

// index 3 = ENTER

// index 4 = RESET



int stage1LastRawButtonState[5] = {

  HIGH, HIGH, HIGH, HIGH, HIGH

};



int stage1StableButtonState[5] = {

  HIGH, HIGH, HIGH, HIGH, HIGH

};



unsigned long stage1ButtonChangedMillis[5] = {

  0, 0, 0, 0, 0

};





// ============================================================

//                 STAGE 1 FUNCTION DECLARATIONS

// ============================================================



void setupStage1Hardware();

void startStage1();

void updateStage1StartDelay();

void updateStage1();



void generateStage1Sequence();

void playStage1Sequence();

void beginStage1InputPhase();



void handleStage1Button(int buttonIndex);

void handleStage1Enter();

void handleStage1Reset();



void checkStage1Inactivity();

void startStage1FastAlert();

void stopStage1FastAlert();



void startStage1BackgroundBuzzer();

void updateStage1Buzzer();

void stage1BuzzerTurnOn();

void stage1BuzzerTurnOff();



void startStage1WrongWarning();

void updateStage1WrongWarning();



void startStage1SuccessSweep();

void updateStage1SuccessSweep();



void completeStage1();

// Stage 2 radar function declarations (explicit prototypes prevent Arduino IDE errors).
void setupStage2Radar();
void startStage2();
void updateStage2();
void beginStage2Evaluation();
void resetStage2EvaluationStats();
void sampleStage2Radar();
bool stage2EvaluationPassed();
void failStage2AndRestartStage1(const char* reason);
void finishStage2();
void scheduleStage2Wait();
void handleStage2Deadline();
bool stage2EvaluationDataValid();
void captureStage2EvaluationStats();
void logStage2Evaluation(bool passed);
String getStage2StateText();
String getStage2ProgressText();
void startStage3();
void updateStage3();
void scheduleStage3Wait();
void beginStage3Evaluation();
void finishStage3();
void failStage3AndRestartStage1(const char* reason);
String getStage3StateText();
String getStage3ProgressText();
void updateStage1FailureBuzzer();



void stage1AllLEDsOff();

void stage1SetLED(int index, bool state);

void stage1ShowOnlyLED(int index);



bool stage1ReadButtonPressed(int index);

void resetStage1Input();



String getStage1StateText();

String getStage1BuzzerText();

String getStage1InputText();

String getStage1ProgressText();





// ============================================================

//                 GENERAL CONFIGURATION

// ============================================================



const int TOTAL_ALARM_STAGES = 3;



const int MAX_ALARMS = 10;





// ============================================================

//                 BUZZER PWM CONFIGURATION

// ============================================================



const int BUZZER_PWM_FREQUENCY = 2000;

const int BUZZER_PWM_RESOLUTION = 8;





// ============================================================

//                 SWITCH CONFIGURATION

// ============================================================

//

// The OFF switch is a normally-ON / NC switch.

//

// Normal condition:

//     GPIO18 = LOW

//

// Switch activated:

//     GPIO18 = HIGH

//

// Therefore:

//     HIGH = Alarm OFF requested

// ============================================================



const int ALARM_OFF_ACTIVE_STATE = HIGH;





// Non-blocking debounce time

const unsigned long SWITCH_DEBOUNCE_MS = 50;


// ============================================================
// NIGHTTIME LDR DISMISSAL VERIFICATION
// ============================================================
//
// LDR restriction is active from 6:00 PM inclusive until
// 6:00 AM exclusive, according to the DS3231 RTC.
//
// DIGITAL LDR MODULE LOGIC (corrected to actual hardware):
//     GPIO35 HIGH = DARK
//     GPIO35 LOW  = BRIGHT
//
// The LDR is read using digitalRead(), not analogRead().
// The DARK -> BRIGHT sequence and 5-second continuous BRIGHT
// qualification are preserved from the original firmware.
//
// The diagnostic interval mirrors the supplied standalone LDR
// test's 500 ms reporting cadence, without using delay().
//

const unsigned long LDR_BRIGHT_REQUIRED_MS = 5000;
const unsigned long LDR_DIAGNOSTIC_INTERVAL_MS = 500;






// ============================================================

//                 HARDWARE OBJECTS

// ============================================================



// LDR verification state (used only while an alarm is active at night).
bool ldrNightTrackingActive = false;
bool ldrSawDarkSinceNightTrackingStarted = false;
bool ldrBrightTimerRunning = false;
bool ldrBrightQualified = false;
unsigned long ldrBrightStartMillis = 0;
int ldrLastCondition = -1; // -1 unknown, 0 BRIGHT, 2 DARK (digital LDR has no MODERATE state)
unsigned long ldrLastDiagnosticMillis = 0; // non-blocking 500 ms diagnostic cadence

RTC_DS3231 rtc;

WebServer server(80);

Preferences preferences;

// ============================================================
//                 LITTLEFS SESSION / RADAR CSV STORAGE
// ============================================================

static const char* SESSION_CSV_FILE = "/session.csv";
static const char* RADAR_CSV_FILE = "/radardata.csv";
static const uint32_t CSV_RETENTION_SECONDS = 7UL * 24UL * 60UL * 60UL;

String activeSessionId = "";
String sessionAlarmSetTime = "";
String sessionAlarmRingStartTime = "";
String sessionAlarmOffTime = "";
String sessionStage1StartTime = "";
String sessionStage1EndTime = "";
String sessionStage2StartTime = "";
String sessionStage2EndTime = "";
String sessionStage3StartTime = "";
String sessionStage3EndTime = "";
String sessionStage1Result = "NOT STARTED";
String sessionFinalStatus = "IN PROGRESS";
String sessionFailureStage = "";
String sessionFailureReason = "";
uint32_t sessionPatternSuccessCount = 0;
uint32_t sessionPatternFailureCount = 0;
uint32_t sessionStage2PassCount = 0;
uint32_t sessionStage2FailCount = 0;
uint32_t sessionStage2SensorErrorCount = 0;
uint32_t sessionStage3PassCount = 0;
uint32_t sessionStage3FailCount = 0;
uint32_t sessionStage3SensorErrorCount = 0;
uint32_t stage2WindowIndex = 0;
String stage2CurrentWindowStartTime = "";
String stage3CurrentWindowStartTime = "";
uint32_t stage3WindowIndex = 0;
bool sessionRecordWritten = false;
unsigned long lastCsvPruneMillis = 0;

String rtcTimestamp();
String csvEscape(const String& value);
void initializeCsvFiles();
void pruneCsvFiles();
void pruneCsvFile(const char* path, const char* header);
void beginStoredSession(int alarmIndex);
void finishStoredSession(const String& finalStatus, const String& failureStage = "", const String& failureReason = "");
void appendSessionCsvRow();
void appendRadarCsvRow(uint8_t stageNumber, uint32_t windowIndex,
                       const String& windowStart, const String& windowEnd,
                       uint32_t validSamples, uint32_t movementSamples,
                       uint32_t stationarySamples,
                       float movingEnergyAvg, float stationaryEnergyAvg,
                       uint8_t movingEnergyMax, uint8_t stationaryEnergyMax,
                       const String& result, uint32_t sensorErrors);
void handleDownloadSessionCsv();
void handleDownloadRadarCsv();






// ============================================================

//                 ALARM DATA STRUCTURE

// ============================================================



struct Alarm {



  int hour;

  int minute;



  bool enabled;

  bool daily;



  int lastTriggeredYear;

  int lastTriggeredMonth;

  int lastTriggeredDay;

};





// ============================================================

//                 ALARM STATES

// ============================================================



enum AlarmState {



  ALARM_IDLE,

  ALARM_RINGING,

  ALARM_ESCALATED,

  ALARM_DISMISSED

};





// ============================================================

//                 GLOBAL VARIABLES

// ============================================================



Alarm alarms[MAX_ALARMS];



AlarmState alarmState = ALARM_IDLE;



int activeAlarmIndex = -1;



int currentAlarmStage = 1;



unsigned long alarmStageStartedMillis = 0;



unsigned long lastBuzzerPatternMillis = 0;



// Current position inside the active buzzer pattern.

int buzzerPatternStep = 0;





// ============================================================

//                 SWITCH DEBOUNCE VARIABLES

// ============================================================



int lastRawSwitchState = LOW;



int stableSwitchState = LOW;



unsigned long switchChangedMillis = 0;





// ============================================================

//                 FUNCTION DECLARATIONS

// ============================================================



void loadAlarms();

void saveAlarm(int index);

void clearAlarm(int index);



void checkScheduledAlarms();

void startAlarm(int index);

void stopAlarmOutput();

void dismissAlarm();



void updateAlarmStage();

void updateAlarmOutput();



void updateOffSwitch();

bool isNightLdrWindow();
void resetLdrVerification();
void updateLdrVerification();



void setBuzzerLevel(int level);

void buzzerOn(int level);

void buzzerOff();



void handleRoot();

void handleData();

void handleSetRTC();



void handleAddAlarm();

void handleDeleteAlarm();

void handleToggleAlarm();
void handleDownloadSessionCsv();
void handleDownloadRadarCsv();



String twoDigits(int value);



unsigned long getCurrentStageDuration();

int getCurrentStageBuzzerLevel();

int getCurrentBuzzerPulseCount();

unsigned long getCurrentBuzzerStepDuration();

void resetBuzzerPattern();





// ============================================================

//                         SETUP

// ============================================================



void setup() {



  Serial.begin(115200);



  delay(500);



  randomSeed(esp_random());



  Serial.println();

  Serial.println("======================================");

  Serial.println("       SMART ALARM SYSTEM");

  Serial.println("======================================");





  // ----------------------------------------------------------

  // I2C

  // ----------------------------------------------------------



  Wire.begin(I2C_SDA, I2C_SCL);



  if (!rtc.begin()) {



    Serial.println("ERROR: DS3231 not found!");



  } else {



    Serial.println("DS3231 detected.");



    if (rtc.lostPower()) {



      Serial.println("WARNING: RTC lost power.");

      Serial.println("RTC needs synchronization.");



    }

  }





  // ----------------------------------------------------------

  // LDR DIGITAL INPUT
  // ----------------------------------------------------------
  //
  // LM393 module DO -> ESP32 GPIO35.
  // Actual digital logic: HIGH = DARK, LOW = BRIGHT.
  // GPIO35 is input-only on the classic ESP32, which is suitable here.
  //
  // Initialize persistent CSV storage without formatting existing flash data.
  initializeCsvFiles();

  pinMode(LDR_PIN, INPUT);
  ldrLastDiagnosticMillis = millis();
  Serial.println("Digital LDR input ready on GPIO35 (HIGH=DARK, LOW=BRIGHT).");

  // Initialize LD2410C for Stage 2.
  setupStage2Radar();


  // ----------------------------------------------------------
  // STAGE 1 HARDWARE

  // ----------------------------------------------------------



  setupStage1Hardware();





  // ----------------------------------------------------------

  // ALARM OFF SWITCH

  // ----------------------------------------------------------



  pinMode(ALARM_OFF_PIN, INPUT_PULLUP);



  lastRawSwitchState = digitalRead(ALARM_OFF_PIN);

  stableSwitchState = lastRawSwitchState;



  switchChangedMillis = millis();





  // ----------------------------------------------------------

  // BUZZER PWM

  // ----------------------------------------------------------



  if (!ledcAttach(

        BUZZER_PIN,

        BUZZER_PWM_FREQUENCY,

        BUZZER_PWM_RESOLUTION)) {



    Serial.println("ERROR: Failed to attach buzzer PWM.");



  } else {



    Serial.println("Buzzer PWM ready.");

  }



  buzzerOff();





  // ----------------------------------------------------------

  // LOAD STORED ALARMS

  // ----------------------------------------------------------



  loadAlarms();





  // ----------------------------------------------------------

  // WIFI ACCESS POINT

  // ----------------------------------------------------------



  WiFi.mode(WIFI_AP);



  WiFi.softAP(ssid, password);



  Serial.println();

  Serial.println("WiFi Access Point started.");



  Serial.print("SSID: ");

  Serial.println(ssid);



  Serial.print("IP Address: ");

  Serial.println(WiFi.softAPIP());





  // ----------------------------------------------------------

  // WEB SERVER ROUTES

  // ----------------------------------------------------------



  server.on("/", handleRoot);



  server.on("/data", handleData);



  server.on("/set-rtc", HTTP_GET, handleSetRTC);



  server.on("/add-alarm", HTTP_GET, handleAddAlarm);



  server.on("/delete-alarm", HTTP_GET, handleDeleteAlarm);



  server.on("/toggle-alarm", HTTP_GET, handleToggleAlarm);
  server.on("/download-session", HTTP_GET, handleDownloadSessionCsv);
  server.on("/download-radar", HTTP_GET, handleDownloadRadarCsv);





  server.begin();



  Serial.println("Web server started.");



  Serial.println("======================================");

  Serial.println("SYSTEM READY");

  Serial.println("======================================");

}





// ============================================================

//                         LOOP

// ============================================================



void loop() {



  server.handleClient();

  if (millis() - lastCsvPruneMillis >= 3600000UL) {
    lastCsvPruneMillis = millis();
    pruneCsvFiles();
  }

  if (radarReady) radar.check();





  // ----------------------------------------------------------

  // Check scheduled alarms

  // ----------------------------------------------------------



  checkScheduledAlarms();


  // Update nighttime LDR verification before processing an OFF press.
  updateLdrVerification();





  // ----------------------------------------------------------

  // Update physical OFF switch

  // ----------------------------------------------------------



  updateOffSwitch();





  // ----------------------------------------------------------

  // If alarm is active, update stage

  // ----------------------------------------------------------



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    updateAlarmStage();



    updateAlarmOutput();

  }





  // ----------------------------------------------------------

  // Stage 1 wake-verification challenge

  // ----------------------------------------------------------



  if (stage1StartPending) {

    updateStage1StartDelay();

  }



  if (stage1State != STAGE1_IDLE &&

      stage1State != STAGE1_COMPLETE) {



    updateStage1();

  }

  updateStage2();
  updateStage3();
  updateStage1FailureBuzzer();

}





// ============================================================

//                 ALARM STORAGE

// ============================================================



void loadAlarms() {



  preferences.begin("alarms", true);



  for (int i = 0; i < MAX_ALARMS; i++) {



    String prefix = "a" + String(i) + "_";



    alarms[i].hour =

        preferences.getInt((prefix + "hour").c_str(), -1);



    alarms[i].minute =

        preferences.getInt((prefix + "min").c_str(), -1);



    alarms[i].enabled =

        preferences.getBool((prefix + "en").c_str(), false);



    alarms[i].daily =

        preferences.getBool((prefix + "daily").c_str(), true);



    alarms[i].lastTriggeredYear =

        preferences.getInt((prefix + "ly").c_str(), 0);



    alarms[i].lastTriggeredMonth =

        preferences.getInt((prefix + "lm").c_str(), 0);



    alarms[i].lastTriggeredDay =

        preferences.getInt((prefix + "ld").c_str(), 0);

  }



  preferences.end();





  Serial.println("Stored alarms loaded.");



  for (int i = 0; i < MAX_ALARMS; i++) {



    if (alarms[i].hour >= 0) {



      Serial.print("Alarm ");

      Serial.print(i);

      Serial.print(": ");



      Serial.print(twoDigits(alarms[i].hour));

      Serial.print(":");

      Serial.print(twoDigits(alarms[i].minute));



      Serial.print("  ");



      Serial.print(

          alarms[i].daily ? "Daily" : "One-Time"

      );



      Serial.print("  ");



      Serial.println(

          alarms[i].enabled ? "ON" : "OFF"

      );

    }

  }

}





// ============================================================

//                 SAVE ONE ALARM

// ============================================================



void saveAlarm(int index) {



  if (index < 0 || index >= MAX_ALARMS) {

    return;

  }



  preferences.begin("alarms", false);



  String prefix = "a" + String(index) + "_";



  preferences.putInt(

      (prefix + "hour").c_str(),

      alarms[index].hour

  );



  preferences.putInt(

      (prefix + "min").c_str(),

      alarms[index].minute

  );



  preferences.putBool(

      (prefix + "en").c_str(),

      alarms[index].enabled

  );



  preferences.putBool(

      (prefix + "daily").c_str(),

      alarms[index].daily

  );



  preferences.putInt(

      (prefix + "ly").c_str(),

      alarms[index].lastTriggeredYear

  );



  preferences.putInt(

      (prefix + "lm").c_str(),

      alarms[index].lastTriggeredMonth

  );



  preferences.putInt(

      (prefix + "ld").c_str(),

      alarms[index].lastTriggeredDay

  );



  preferences.end();

}





// ============================================================

//                 CLEAR ONE ALARM

// ============================================================



void clearAlarm(int index) {



  if (index < 0 || index >= MAX_ALARMS) {

    return;

  }



  alarms[index].hour = -1;

  alarms[index].minute = -1;



  alarms[index].enabled = false;

  alarms[index].daily = true;



  alarms[index].lastTriggeredYear = 0;

  alarms[index].lastTriggeredMonth = 0;

  alarms[index].lastTriggeredDay = 0;



  saveAlarm(index);

}





// ============================================================

//                 CHECK SCHEDULED ALARMS

// ============================================================



void checkScheduledAlarms() {



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    return;

  }





  DateTime now = rtc.now();





  for (int i = 0; i < MAX_ALARMS; i++) {



    if (!alarms[i].enabled) {

      continue;

    }



    if (alarms[i].hour < 0) {

      continue;

    }





    if (now.hour() != alarms[i].hour) {

      continue;

    }



    if (now.minute() != alarms[i].minute) {

      continue;

    }





    if (alarms[i].lastTriggeredYear == now.year() &&

        alarms[i].lastTriggeredMonth == now.month() &&

        alarms[i].lastTriggeredDay == now.day()) {



      continue;

    }





    alarms[i].lastTriggeredYear = now.year();

    alarms[i].lastTriggeredMonth = now.month();

    alarms[i].lastTriggeredDay = now.day();



    saveAlarm(i);





    if (!alarms[i].daily) {



      alarms[i].enabled = false;



      saveAlarm(i);

    }





    startAlarm(i);



    break;

  }

}





// ============================================================

//                 START ALARM

// ============================================================



void startAlarm(int index) {



  stage1State = STAGE1_IDLE;

  stage1Complete = false;

  stage1StartPending = false;

  stage1FastAlert = false;

  stage1BuzzerTurnOff();

  stage1AllLEDsOff();



  activeAlarmIndex = index;

  beginStoredSession(index);



  currentAlarmStage = 1;



  alarmStageStartedMillis = millis();



  resetBuzzerPattern();



  alarmState = ALARM_RINGING;

  resetLdrVerification();





  Serial.println();

  Serial.println("======================================");

  Serial.println("ALARM STARTED");

  Serial.println("Stage 1");

  Serial.println("======================================");

}





// ============================================================

//                 UPDATE ALARM STAGE

// ============================================================



void updateAlarmStage() {



  if (currentAlarmStage >= TOTAL_ALARM_STAGES) {



    alarmState = ALARM_ESCALATED;



    return;

  }





  unsigned long duration =

      getCurrentStageDuration();





  unsigned long elapsed =

      millis() - alarmStageStartedMillis;





  if (elapsed >= duration) {



    currentAlarmStage++;



    alarmStageStartedMillis = millis();



    resetBuzzerPattern();



    alarmState = ALARM_ESCALATED;





    Serial.println();

    Serial.println("--------------------------------------");



    Serial.print("ALARM ESCALATED TO PATTERN ");

    Serial.println(currentAlarmStage);



    Serial.print("Buzzer level: ");

    Serial.println(getCurrentStageBuzzerLevel());



    Serial.println("--------------------------------------");

  }

}





// ============================================================

//                 UPDATE ALARM OUTPUT

// ============================================================



void updateAlarmOutput() {



  unsigned long now = millis();



  unsigned long stepDuration =

      getCurrentBuzzerStepDuration();





  if (now - lastBuzzerPatternMillis >= stepDuration) {



    lastBuzzerPatternMillis = now;



    int pulseCount = getCurrentBuzzerPulseCount();



    buzzerPatternStep++;



    int totalSteps = pulseCount * 2;



    if (buzzerPatternStep >= totalSteps) {



      buzzerPatternStep = 0;

    }





    if ((buzzerPatternStep % 2) == 0) {



      buzzerOn(getCurrentStageBuzzerLevel());



    } else {



      buzzerOff();

    }

  }

}





// ============================================================

//                 RESET BUZZER PATTERN

// ============================================================



void resetBuzzerPattern() {



  buzzerPatternStep = 0;



  lastBuzzerPatternMillis = millis();



  buzzerOn(getCurrentStageBuzzerLevel());

}





// ============================================================

//                 GET CURRENT STAGE DURATION

// ============================================================



unsigned long getCurrentStageDuration() {



  switch (currentAlarmStage) {



    case 1:

      return STAGE_1_DURATION_MS;



    case 2:

      return STAGE_2_DURATION_MS;



    case 3:

      return 0;



    default:

      return 0;

  }

}





// ============================================================

//                 GET CURRENT STAGE BUZZER LEVEL

// ============================================================



int getCurrentStageBuzzerLevel() {



  switch (currentAlarmStage) {



    case 1:

      return STAGE_1_BUZZER_LEVEL;



    case 2:

      return STAGE_2_BUZZER_LEVEL;



    case 3:

      return STAGE_3_BUZZER_LEVEL;



    default:

      return STAGE_3_BUZZER_LEVEL;

  }

}





// ============================================================

//                 GET CURRENT BUZZER PULSE COUNT

// ============================================================



int getCurrentBuzzerPulseCount() {



  switch (currentAlarmStage) {



    case 1:

      return 1;



    case 2:

      return 2;



    case 3:

      return 3;



    default:

      return 3;

  }

}





// ============================================================

//                 GET CURRENT BUZZER STEP DURATION

// ============================================================



unsigned long getCurrentBuzzerStepDuration() {



  int pulseCount = getCurrentBuzzerPulseCount();



  if ((buzzerPatternStep % 2) == 1 &&

      buzzerPatternStep == (pulseCount * 2 - 1)) {



    return BUZZER_LONG_DELAY_MS;

  }



  return BUZZER_SHORT_DELAY_MS;

}





// ============================================================

//                 BUZZER ON

// ============================================================



void buzzerOn(int level) {



  level = constrain(level, 0, 255);



  ledcWrite(BUZZER_PIN, level);

}





// ============================================================

//                 BUZZER OFF

// ============================================================



void buzzerOff() {



  ledcWrite(BUZZER_PIN, 0);

}





// ============================================================

//                 SET BUZZER LEVEL

// ============================================================



void setBuzzerLevel(int level) {



  level = constrain(level, 0, 255);



  ledcWrite(BUZZER_PIN, level);

}





// ============================================================

//                 STOP ALARM OUTPUT

// ============================================================



void stopAlarmOutput() {



  buzzerOff();



  buzzerPatternStep = 0;

}





// ============================================================

//                 DISMISS ALARM

// ============================================================



void dismissAlarm() {



  if (alarmState == ALARM_IDLE) {

    return;

  }





  stopAlarmOutput();

  if (activeSessionId.length() > 0) { sessionAlarmOffTime = rtcTimestamp(); appendSessionCsvRow(); }



  alarmState = ALARM_DISMISSED;

  resetLdrVerification();



  activeAlarmIndex = -1;



  currentAlarmStage = 1;





  Serial.println();

  Serial.println("======================================");

  Serial.println("ALARM DISMISSED");

  Serial.println("Preparing STAGE 1 wake verification");

  Serial.print("Transition delay: ");

  Serial.print(ALARM_TO_STAGE1_DELAY_MS);

  Serial.println(" ms");

  Serial.println("======================================");



  stage1StartPending = true;

  stage1StartPendingMillis = millis();

  stage1State = STAGE1_IDLE;

}





// ============================================================

// ============================================================
// NIGHTTIME LDR VERIFICATION HELPERS
// ============================================================

bool isNightLdrWindow() {

  DateTime now = rtc.now();

  // Night window: 18:00:00 through 23:59:59, or 00:00:00 through 05:59:59.
  return (now.hour() >= 18 || now.hour() < 6);
}


void resetLdrVerification() {

  ldrNightTrackingActive = false;
  ldrSawDarkSinceNightTrackingStarted = false;
  ldrBrightTimerRunning = false;
  ldrBrightQualified = false;
  ldrBrightStartMillis = 0;
  ldrLastCondition = -1;

  // Reset the non-blocking diagnostic timer as well. This does not
  // alter the alarm's stage timing or any Stage 1/2/3 state.
  ldrLastDiagnosticMillis = millis();
}


void updateLdrVerification() {

  // ----------------------------------------------------------
  // LDR VERIFICATION IS ONLY REQUIRED WHILE THE ALARM IS ACTIVE.
  // ----------------------------------------------------------

  bool alarmActive = (alarmState == ALARM_RINGING ||
                      alarmState == ALARM_ESCALATED);

  if (!alarmActive) {
    resetLdrVerification();
    return;
  }

  // During daytime, the LDR must not restrict alarm dismissal.
  if (!isNightLdrWindow()) {
    if (ldrNightTrackingActive || ldrSawDarkSinceNightTrackingStarted ||
        ldrBrightTimerRunning || ldrBrightQualified) {
      Serial.println("LDR nighttime restriction inactive (06:00-17:59).");
    }

    resetLdrVerification();
    return;
  }

  // Start a fresh verification window when nighttime monitoring becomes active.
  if (!ldrNightTrackingActive) {
    ldrNightTrackingActive = true;
    ldrSawDarkSinceNightTrackingStarted = false;
    ldrBrightTimerRunning = false;
    ldrBrightQualified = false;
    ldrBrightStartMillis = 0;
    ldrLastCondition = -1;

    Serial.println();
    Serial.println("Nighttime LDR verification active (18:00-05:59).");
    Serial.println("Digital LDR logic: HIGH = DARK, LOW = BRIGHT.");
    Serial.println("Waiting for DARK to be observed, followed by BRIGHT for 5 continuous seconds.");
  }

  // ----------------------------------------------------------
  // DIGITAL LDR DETECTION (corrected polarity)
  // ----------------------------------------------------------
  //
  // Actual LM393 digital-output behaviour:
  //
  //     digitalRead(GPIO35) == HIGH -> DARK
  //     digitalRead(GPIO35) == LOW  -> BRIGHT
  //
  // There is no analog threshold and no MODERATE condition in
  // this digital implementation.
  //

  int sensorState = digitalRead(LDR_PIN);
  unsigned long nowMillis = millis();

  // Actual module logic:
  // DARK   = HIGH
  // BRIGHT = LOW
  bool isDark   = (sensorState == HIGH);
  bool isBright = (sensorState == LOW);

  int condition = isDark ? 2 : 0;
  // Existing state values are retained for minimal integration:
  // condition 0 = BRIGHT, condition 2 = DARK.

  // Print the same HIGH/DARK or LOW/BRIGHT diagnostic, using a
  // non-blocking 500 ms interval.
  if (nowMillis - ldrLastDiagnosticMillis >=
      LDR_DIAGNOSTIC_INTERVAL_MS) {

    ldrLastDiagnosticMillis = nowMillis;

    if (isDark) {
      Serial.println("Logic HIGH (1) - DARK");
    } else {
      Serial.println("Logic LOW (0) - BRIGHT");
    }
  }

  if (condition != ldrLastCondition) {
    Serial.print("LDR digital state: ");
    Serial.print(isDark ? "HIGH (1)" : "LOW (0)");
    Serial.print(" | ");
    Serial.println(condition == 0 ? "BRIGHT" : "DARK");

    ldrLastCondition = condition;
  }

  // ----------------------------------------------------------
  // DARK OBSERVATION
  // ----------------------------------------------------------
  //
  // A DARK reading after nighttime tracking starts arms the
  // subsequent BRIGHT transition. Any return to DARK cancels
  // the current BRIGHT qualification timer.
  //

  if (condition == 2) {   // DARK

    if (!ldrSawDarkSinceNightTrackingStarted) {
      ldrSawDarkSinceNightTrackingStarted = true;
      Serial.println("LDR: DARK observed; waiting for a new BRIGHT transition.");
    }

    ldrBrightTimerRunning = false;
    ldrBrightQualified = false;
    return;
  }

  // ----------------------------------------------------------
  // BRIGHT OBSERVATION AND 5-SECOND QUALIFICATION
  // ----------------------------------------------------------

  if (condition == 0) {   // BRIGHT

    // Existing BRIGHT is not accepted until DARK has first
    // been observed during this nighttime alarm tracking window.
    if (!ldrSawDarkSinceNightTrackingStarted) {
      ldrBrightTimerRunning = false;
      ldrBrightQualified = false;
      return;
    }

    // Start timing when BRIGHT is first detected after DARK.
    if (!ldrBrightTimerRunning && !ldrBrightQualified) {
      ldrBrightTimerRunning = true;
      ldrBrightStartMillis = nowMillis;
      Serial.println("LDR: new BRIGHT transition detected; 5-second timer started.");
    }

    // BRIGHT must remain continuously LOW for the full interval.
    if (ldrBrightTimerRunning && !ldrBrightQualified &&
        nowMillis - ldrBrightStartMillis >= LDR_BRIGHT_REQUIRED_MS) {

      ldrBrightQualified = true;
      Serial.println("LDR: BRIGHT qualified for 5 continuous seconds. Alarm OFF may now be accepted while it remains bright.");
    }

    return;
  }

}


//                 OFF SWITCH

// ============================================================



void updateOffSwitch() {



  int rawState = digitalRead(ALARM_OFF_PIN);





  if (rawState != lastRawSwitchState) {



    switchChangedMillis = millis();



    lastRawSwitchState = rawState;

  }





  if ((millis() - switchChangedMillis) >=

      SWITCH_DEBOUNCE_MS) {



    if (rawState != stableSwitchState) {



      stableSwitchState = rawState;





      if (stableSwitchState ==

          ALARM_OFF_ACTIVE_STATE) {



        if (alarmState == ALARM_RINGING ||
            alarmState == ALARM_ESCALATED) {

          if (isNightLdrWindow() && !ldrBrightQualified) {
            Serial.println();
            Serial.println("ALARM OFF rejected: nighttime LDR condition not satisfied.");
            Serial.println("Required: observe DARK after alarm/night tracking starts, then BRIGHT continuously for 5 seconds.");
            // Do not dismiss the alarm or reset buzzer escalation.
          } else {
            Serial.println("Alarm OFF accepted.");
            if (isNightLdrWindow()) {
              Serial.println("Nighttime LDR condition satisfied.");
            } else {
              Serial.println("Daytime: LDR restriction is disabled.");
            }
            dismissAlarm();
          }
        }

      }

    }

  }

}





// ============================================================

//                 FORMAT TWO DIGITS

// ============================================================



String twoDigits(int value) {



  if (value < 10) {

    return "0" + String(value);

  }



  return String(value);

}





// ============================================================

//                 WEB DASHBOARD

// ============================================================



void handleRoot() {



  String html = R"rawliteral(



<!DOCTYPE html>



<html>



<head>



<meta name="viewport"

      content="width=device-width, initial-scale=1">



<title>Smart Alarm</title>



<style>



body {

  font-family: Arial, sans-serif;

  margin: 20px;

  background: #07111f;

  color: #eaf2ff;

}



.container {

  max-width: 700px;

  margin: auto;

}



.card {

  background: #0d1b2e;

  padding: 18px;

  margin-bottom: 15px;

  border-radius: 12px;

  border: 1px solid #193452;

  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);

}



h1 {

  margin-top: 0;

  color: #ffffff;

}



h2 {

  margin-bottom: 10px;

  color: #dcecff;

}



h3 {

  color: #c8ddf7;

}



.time {

  font-size: 42px;

  font-weight: bold;

  color: #ffffff;

}



button {

  padding: 10px 15px;

  margin: 4px;

  cursor: pointer;

  border: 1px solid #31577f;

  border-radius: 7px;

  background: #163452;

  color: #ffffff;

}



button:hover {

  background: #1e486e;

}



input, select {

  padding: 8px;

  margin: 4px;

  border: 1px solid #31577f;

  border-radius: 6px;

  background: #091727;

  color: #ffffff;

}



.alarmRow {

  padding: 10px;

  border-bottom: 1px solid #27415d;

}



.status {

  font-weight: bold;

  color: #9fd0ff;

}



</style>



</head>





<body>



<div class="container">



<div class="card">



<h1>SMART ALARM</h1>



<h2>RTC</h2>



<div id="rtcTime" class="time">

--:--:--

</div>



<p id="rtcStatus">

Checking...

</p>



<button onclick="syncRTC()">

SYNC RTC TO CURRENT TIME

</button>



</div>





<div class="card">



<h2>ALARMS</h2>



<div id="alarmList">

Loading...

</div>



<br>



<h3>Add Alarm</h3>



<form onsubmit="addAlarm(); return false;">



Time:



<input

  type="time"

  id="alarmTime"

  required

>





<br>



Repeat:



<select id="alarmRepeat">



<option value="daily">

Daily

</option>



<option value="once">

One Time

</option>



</select>



<br>



<button type="submit">

Save Alarm

</button>



</form>



</div>





<div class="card">



<h2>CURRENT STATUS</h2>



<p>

System:

<span id="systemStatus"

      class="status">

-

</span>

</p>



<p>

Alarm:

<span id="alarmStatus"

      class="status">

-

</span>

</p>



<p>

Stage:

<span id="alarmStage"

      class="status">

-

</span>

</p>



<p>

Buzzer:

<span id="buzzerStatus"

      class="status">

-

</span>

</p>



<p>

Pattern:

<span id="patternStatus"

      class="status">

-

</span>

</p>



</div>





<div class="card">
<h2>SESSION DATA EXPORT</h2>
<p>Download the CSV records saved in ESP32 LittleFS flash.</p>
<a href="/download-session"><button type="button">Download session.csv</button></a>
<a href="/download-radar"><button type="button">Download radardata.csv</button></a>
</div>

<div class="card">



<h2>STAGE 1 &mdash; WAKE VERIFICATION</h2>



<p>State: <span id="stage1State" class="status">-</span></p>

<p>Round: <span id="stage1Round" class="status">-</span></p>

<p>Consecutive Success: <span id="stage1Success" class="status">-</span></p>

<p>Current Input: <span id="stage1Input" class="status">-</span></p>

<p>Progress: <span id="stage1Progress" class="status">-</span></p>

<p>Failures: <span id="stage1Failures" class="status">-</span></p>

<p>Buzzer: <span id="stage1Buzzer" class="status">-</span></p>



</div>





<div class="card">
<h2>STAGE 2 &mdash; RADAR WAKE VERIFICATION</h2>
<p>Stage 2 state: <span id="stage2State" class="status">INACTIVE</span></p>
<p>Radar connection: <span id="stage2RadarReady" class="status">-</span></p>
<p>Stage 2 session remaining: <span id="stage2SessionRemaining" class="status">60m 0s</span></p>
<p>Current phase timer: <span id="stage2PhaseRemaining" class="status">-</span></p>
<p>Consecutive valid passes: <span id="stage2Progress" class="status">0 / 6</span></p>
<p>Late-session recovery: <span id="stage2LateRecovery" class="status">NOT ACTIVE</span></p>
<p>Current radar presence: <span id="stage2Presence" class="status">-</span></p>
<p>Moving target detected: <span id="stage2Moving" class="status">-</span></p>
<p>Stationary target detected: <span id="stage2Stationary" class="status">-</span></p>
<p>Current evaluation samples: <span id="stage2Samples" class="status">0</span></p>
<p>Presence samples: <span id="stage2PresenceSamples" class="status">0</span></p>
<p>Moving-only samples (of all samples): <span id="stage2MovingSamples" class="status">0</span></p>
<p>Stationary-only samples (of all samples): <span id="stage2StationarySamples" class="status">0</span></p>
<p>Both moving and stationary flags active (exclusive category): <span id="stage2BothSamples" class="status">0</span></p>
<p>Activity transitions: <span id="stage2Transitions" class="status">0</span></p>
<p>Last evaluation result: <span id="stage2LastResult" class="status">NOT RUN</span></p>
<p>Last evaluation presence: <span id="stage2LastPresenceRatio" class="status">-</span></p>
<p>Last evaluation moving-only ratio (of all samples): <span id="stage2LastMovingRatio" class="status">-</span></p>
<p>Last evaluation stationary-only ratio (of all samples): <span id="stage2LastStationaryRatio" class="status">-</span></p>
<p>Last evaluation transitions: <span id="stage2LastTransitions" class="status">0</span></p>
<p><small>Experimental wake-verification heuristic; radar presence/activity is not a medical sleep detector.</small></p>
</div>

<div class="card">
<h2>STAGE 3 &mdash; EXTENDED RADAR VERIFICATION</h2>
<p>Stage 3 state: <span id="stage3State" class="status">WAITING FOR STAGE 2</span></p>
<p>Stage 3 session remaining: <span id="stage3SessionRemaining" class="status">2h 0m 0s</span></p>
<p>Current phase timer: <span id="stage3PhaseRemaining" class="status">-</span></p>
<p>Consecutive valid passes: <span id="stage3Progress" class="status">0 / 6</span></p>
<p>Last Stage 3 evaluation: <span id="stage3LastResult" class="status">NOT RUN</span></p>
<p><small>Stage 3 uses 3-minute evaluations separated by randomized 10-15 minute waits. The 2-hour deadline allows six consecutive evaluations to fit.</small></p>
</div>

</div>








<script>





function updateData() {



  fetch('/data')



    .then(response => response.json())



    .then(data => {



      document.getElementById(

        'rtcTime'

      ).innerText = data.time;





      document.getElementById(

        'rtcStatus'

      ).innerText = data.rtcStatus;





      document.getElementById(

        'systemStatus'

      ).innerText = data.system;





      document.getElementById(

        'alarmStatus'

      ).innerText = data.alarm;





      document.getElementById(

        'alarmStage'

      ).innerText = data.stage;





      document.getElementById(

        'buzzerStatus'

      ).innerText = data.buzzer;



      document.getElementById(

        'patternStatus'

      ).innerText = data.pattern;



      document.getElementById('stage1State').innerText = data.stage1State;

      document.getElementById('stage1Round').innerText = data.stage1Round;

      document.getElementById('stage1Success').innerText = data.stage1Success + " / " + data.stage1Required;

      document.getElementById('stage1Input').innerText = data.stage1Input;

      document.getElementById('stage1Progress').innerText = data.stage1Progress;

      document.getElementById('stage1Failures').innerText = data.stage1Failures;

      document.getElementById('stage1Buzzer').innerText = data.stage1Buzzer;

      document.getElementById('stage2State').innerText = data.stage2State;
      document.getElementById('stage2RadarReady').innerText = data.stage2RadarReady;
      document.getElementById('stage2PhaseRemaining').innerText = data.stage2PhaseRemaining;
      document.getElementById('stage2SessionRemaining').innerText = data.stage2SessionRemaining;
      document.getElementById('stage2Progress').innerText = data.stage2Progress;
      document.getElementById('stage2LateRecovery').innerText = data.stage2LateRecovery;
      document.getElementById('stage2Presence').innerText = data.stage2Presence;
      document.getElementById('stage2Moving').innerText = data.stage2Moving;
      document.getElementById('stage2Stationary').innerText = data.stage2Stationary;
      document.getElementById('stage2Samples').innerText = data.stage2Samples;
      document.getElementById('stage2PresenceSamples').innerText = data.stage2PresenceSamples;
      document.getElementById('stage2MovingSamples').innerText = data.stage2MovingSamples;
      document.getElementById('stage2StationarySamples').innerText = data.stage2StationarySamples;
      document.getElementById('stage2BothSamples').innerText = data.stage2BothSamples;
      document.getElementById('stage2Transitions').innerText = data.stage2Transitions;
      document.getElementById('stage2LastResult').innerText = data.stage2LastResult;
      document.getElementById('stage2LastPresenceRatio').innerText = data.stage2LastPresenceRatio;
      document.getElementById('stage2LastMovingRatio').innerText = data.stage2LastMovingRatio;
      document.getElementById('stage2LastStationaryRatio').innerText = data.stage2LastStationaryRatio;
      document.getElementById('stage2LastTransitions').innerText = data.stage2LastTransitions;
      document.getElementById('stage3State').innerText = data.stage3State;
      document.getElementById('stage3SessionRemaining').innerText = data.stage3SessionRemaining;
      document.getElementById('stage3PhaseRemaining').innerText = data.stage3PhaseRemaining;
      document.getElementById('stage3Progress').innerText = data.stage3Progress;
      document.getElementById('stage3LastResult').innerText = data.stage3LastResult;





      let list = "";



      data.alarms.forEach(

        function(a, index) {



          if (a.hour < 0) {

            return;

          }





          let time =

            String(a.hour).padStart(2, '0')

            + ":"

            +

            String(a.minute).padStart(2, '0');





          let type =

            a.daily ? "Daily" : "One Time";





          let status =

            a.enabled ? "ON" : "OFF";





          list +=

            '<div class="alarmRow">'

            +

            '<b>' + time + '</b>'

            +

            ' &nbsp; '

            +

            type

            +

            ' &nbsp; '

            +

            status

            +

            '<br>'

            +

            '<button onclick="toggleAlarm('

            + index +

            ')">'

            +

            (a.enabled ? "Disable" : "Enable")

            +

            '</button>'

            +

            '<button onclick="deleteAlarm('

            + index +

            ')">'

            +

            'Delete'

            +

            '</button>'

            +

            '</div>';

        }

      );





      if (list === "") {



        list =

          "<p>No alarms configured.</p>";

      }





      document.getElementById(

        'alarmList'

      ).innerHTML = list;



    })



    .catch(error => {



      console.log(error);



    });

}





// ============================================================

//                 SYNC RTC

// ============================================================



function syncRTC() {



  const now = new Date();



  const pad =

    n => String(n).padStart(2, '0');





  const time =

    pad(now.getHours())

    + ":"

    + pad(now.getMinutes())

    + ":"

    + pad(now.getSeconds());





  const date =

    now.getFullYear()

    + "-"

    + pad(now.getMonth() + 1)

    + "-"

    + pad(now.getDate());





  fetch(

    '/set-rtc?date='

    + date

    + '&time='

    + time

  )



  .then(() => {



    alert("RTC synchronized.");



    updateData();



  });

}





// ============================================================

//                 ADD ALARM

// ============================================================



function addAlarm() {



  const time =

    document.getElementById(

      'alarmTime'

    ).value;





  const repeat =

    document.getElementById(

      'alarmRepeat'

    ).value;





  if (!time) {

    return;

  }





  fetch(

    '/add-alarm?time='

    + time

    + '&daily='

    + (repeat === "daily" ? "1" : "0")

  )



  .then(() => {



    document.getElementById(

      'alarmTime'

    ).value = "";





    updateData();



  });

}





// ============================================================

//                 DELETE ALARM

// ============================================================



function deleteAlarm(index) {



  fetch(

    '/delete-alarm?index='

    + index

  )



  .then(() => {



    updateData();



  });

}





// ============================================================

//                 TOGGLE ALARM

// ============================================================



function toggleAlarm(index) {



  fetch(

    '/toggle-alarm?index='

    + index

  )



  .then(() => {



    updateData();



  });

}





// ============================================================

//                 LIVE UPDATE

// ============================================================



setInterval(

  updateData,

  1000

);



updateData();





</script>



</body>



</html>



)rawliteral";





  server.send(

    200,

    "text/html",

    html

  );

}





// ============================================================

//                 WEB DATA

// ============================================================



void handleData() {



  DateTime now = rtc.now();





  String json = "{";





  // ----------------------------------------------------------

  // RTC TIME

  // ----------------------------------------------------------



  json += "\"time\":\"";



  json += twoDigits(now.hour());

  json += ":";

  json += twoDigits(now.minute());

  json += ":";

  json += twoDigits(now.second());



  json += "\",";





  // ----------------------------------------------------------

  // RTC STATUS

  // ----------------------------------------------------------



  json += "\"rtcStatus\":\"";



  if (rtc.lostPower()) {



    json += "NEEDS SYNC";



  } else {



    json += "OK";

  }



  json += "\",";





  // ----------------------------------------------------------

  // SYSTEM STATUS

  // ----------------------------------------------------------



  json += "\"system\":\"";



  switch (alarmState) {



    case ALARM_IDLE:

      json += "IDLE";

      break;



    case ALARM_RINGING:

      json += "ALARM / RINGING";

      break;



    case ALARM_ESCALATED:

      json += "ALARM / ESCALATED";

      break;



    case ALARM_DISMISSED:

      json += "ALARM / DISMISSED";

      break;

  }



  json += "\",";





  // ----------------------------------------------------------

  // ALARM STATUS

  // ----------------------------------------------------------



  json += "\"alarm\":\"";



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    json += "RINGING";



  } else if (alarmState == ALARM_DISMISSED) {



    json += "DISMISSED";



  } else {



    json += "Not Ringing";

  }



  json += "\",";





  // ----------------------------------------------------------

  // STAGE

  // ----------------------------------------------------------



  json += "\"stage\":\"";



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    json += String(currentAlarmStage);



  } else {



    json += "-";

  }



  json += "\",";





  // ----------------------------------------------------------

  // BUZZER

  // ----------------------------------------------------------



  json += "\"buzzer\":\"";



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    json += String(

      getCurrentStageBuzzerLevel()

    );



    json += " / 255";



  } else {



    json += "OFF";

  }



  json += "\",";





  // ----------------------------------------------------------

  // BUZZER PATTERN

  // ----------------------------------------------------------



  json += "\"pattern\":\"";



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    switch (currentAlarmStage) {



      case 1:

        json += "SINGLE";

        break;



      case 2:

        json += "DOUBLE";

        break;



      case 3:

        json += "TRIPLE";

        break;



      default:

        json += "-";

        break;

    }



  } else {



    json += "-";

  }



  json += "\",";





  // ----------------------------------------------------------

  // STAGE 1 STATUS

  // ----------------------------------------------------------



  json += "\"stage1State\":\"";

  json += getStage1StateText();

  json += "\",";



  json += "\"stage1Round\":";

  json += String(stage1Round);

  json += ",";



  json += "\"stage1Success\":";

  json += String(stage1ConsecutiveSuccess);

  json += ",";



  json += "\"stage1Required\":";

  json += String(STAGE1_REQUIRED_CONSECUTIVE_SUCCESS);

  json += ",";



  json += "\"stage1Attempt\":";

  json += String(stage1InputCount);

  json += ",";



  json += "\"stage1Failures\":";

  json += String(stage1TotalFailures);

  json += ",";



  json += "\"stage1Input\":\"";

  json += getStage1InputText();

  json += "\",";



  json += "\"stage1Progress\":\"";

  json += getStage1ProgressText();

  json += "\",";



  json += "\"stage1Buzzer\":\"";

  json += getStage1BuzzerText();

  json += "\",";





  // Stage 2 telemetry for the live dashboard.
  json += "\"stage2State\":\"" + getStage2StateText() + "\",";
  json += "\"stage2RadarReady\":\"" + String(radarReady ? "CONNECTED" : "NOT CONNECTED") + "\",";

  unsigned long phaseRemainingMs = 0;
  unsigned long nowMillisForStage2 = millis();
  if (stage2State == STAGE2_RANDOM_WAIT) {
    unsigned long elapsed = nowMillisForStage2 - stage2StateStartedMillis;
    phaseRemainingMs = (elapsed < stage2WaitDurationMs) ? stage2WaitDurationMs - elapsed : 0;
  } else if (stage2State == STAGE2_EVALUATING) {
    unsigned long elapsed = nowMillisForStage2 - stage2EvaluationStartedMillis;
    phaseRemainingMs = (elapsed < STAGE2_EVALUATION_MS) ? STAGE2_EVALUATION_MS - elapsed : 0;
  } else if (stage2State == STAGE2_INVALID_RECHECK_WAIT) {
    unsigned long elapsed = nowMillisForStage2 - stage2StateStartedMillis;
    phaseRemainingMs = (elapsed < STAGE2_INVALID_RECHECK_WAIT_MS) ? STAGE2_INVALID_RECHECK_WAIT_MS - elapsed : 0;
  }
  json += "\"stage2PhaseRemaining\":\"" + String(phaseRemainingMs / 60000UL) + "m " + String((phaseRemainingMs % 60000UL) / 1000UL) + "s\",";
  unsigned long sessionElapsedMs = (stage2State == STAGE2_INACTIVE) ? STAGE2_SESSION_MS :
      (nowMillisForStage2 - stage2SessionStartedMillis);
  unsigned long sessionRemainingMs = (sessionElapsedMs < STAGE2_SESSION_MS) ?
      STAGE2_SESSION_MS - sessionElapsedMs : 0;
  json += "\"stage2SessionRemaining\":\"" + String(sessionRemainingMs / 60000UL) + "m " +
      String((sessionRemainingMs % 60000UL) / 1000UL) + "s\",";
  json += "\"stage2Progress\":\"" + getStage2ProgressText() + "\",";
  json += "\"stage2LateRecovery\":\"" + String(stage2LateRecoveryEligible ? "ELIGIBLE (FINAL 10 MINUTES)" : "NOT ACTIVE") + "\",";
  json += "\"stage2Presence\":\"" + String(stage2LastPresence ? "YES" : "NO") + "\",";
  json += "\"stage2Moving\":\"" + String(stage2LastMoving ? "YES" : "NO") + "\",";
  json += "\"stage2Stationary\":\"" + String(stage2LastStationary ? "YES" : "NO") + "\",";
  json += "\"stage2Samples\":" + String(stage2SampleCount) + ",";
  json += "\"stage2PresenceSamples\":" + String(stage2PresenceSamples) + ",";
  json += "\"stage2MovingSamples\":" + String(stage2MovingSamples) + ",";
  json += "\"stage2StationarySamples\":" + String(stage2StationarySamples) + ",";
  json += "\"stage2BothSamples\":" + String(stage2BothSamples) + ",";
  json += "\"stage2Transitions\":" + String(stage2Transitions) + ",";
  json += "\"stage2LastResult\":\"" + stage2LastResult + "\",";
  json += "\"stage2LastPresenceRatio\":\"" + String(stage2LastPresenceRatio, 1) + "%\",";
  json += "\"stage2LastMovingRatio\":\"" + String(stage2LastMovingRatio, 1) + "%\",";
  json += "\"stage2LastStationaryRatio\":\"" + String(stage2LastStationaryRatio, 1) + "%\",";
  json += "\"stage2LastTransitions\":" + String(stage2LastTransitions) + ",";

  json += "\"stage3State\":\"" + getStage3StateText() + "\",";
  unsigned long stage3PhaseRemainingMs = 0;
  if (stage3State == STAGE3_RANDOM_WAIT) {
    unsigned long elapsed = nowMillisForStage2 - stage3StateStartedMillis;
    stage3PhaseRemainingMs = (elapsed < stage3WaitDurationMs) ? stage3WaitDurationMs - elapsed : 0;
  } else if (stage3State == STAGE3_EVALUATING) {
    unsigned long elapsed = nowMillisForStage2 - stage3EvaluationStartedMillis;
    stage3PhaseRemainingMs = (elapsed < STAGE3_EVALUATION_MS) ? STAGE3_EVALUATION_MS - elapsed : 0;
  } else if (stage3State == STAGE3_INVALID_RECHECK_WAIT) {
    unsigned long elapsed = nowMillisForStage2 - stage3StateStartedMillis;
    stage3PhaseRemainingMs = (elapsed < STAGE2_INVALID_RECHECK_WAIT_MS) ? STAGE2_INVALID_RECHECK_WAIT_MS - elapsed : 0;
  }
  json += "\"stage3PhaseRemaining\":\"" + String(stage3PhaseRemainingMs / 60000UL) + "m " + String((stage3PhaseRemainingMs % 60000UL) / 1000UL) + "s\",";
  unsigned long stage3ElapsedMs =
      (stage3State == STAGE3_INACTIVE && stage3LastResult == "WAITING FOR STAGE 2") ? 0 :
      ((stage3State == STAGE3_INACTIVE) ? STAGE3_SESSION_MS :
       (nowMillisForStage2 - stage3SessionStartedMillis));
  unsigned long stage3RemainingMs = (stage3ElapsedMs < STAGE3_SESSION_MS) ? STAGE3_SESSION_MS - stage3ElapsedMs : 0;
  json += "\"stage3SessionRemaining\":\"" + String(stage3RemainingMs / 3600000UL) + "h " + String((stage3RemainingMs % 3600000UL) / 60000UL) + "m " + String((stage3RemainingMs % 60000UL) / 1000UL) + "s\",";
  json += "\"stage3Progress\":\"" + getStage3ProgressText() + "\",";
  json += "\"stage3LastResult\":\"" + stage3LastResult + "\",";

  json += "\"alarms\":[";





  for (int i = 0; i < MAX_ALARMS; i++) {



    if (i > 0) {

      json += ",";

    }





    json += "{";



    json += "\"hour\":";

    json += String(alarms[i].hour);



    json += ",";



    json += "\"minute\":";

    json += String(alarms[i].minute);



    json += ",";



    json += "\"enabled\":";

    json += alarms[i].enabled ? "true" : "false";



    json += ",";



    json += "\"daily\":";

    json += alarms[i].daily ? "true" : "false";



    json += "}";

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

//                 SET RTC

// ============================================================



void handleSetRTC() {



  if (!server.hasArg("date") ||

      !server.hasArg("time")) {



    server.send(

      400,

      "text/plain",

      "Missing date/time"

    );



    return;

  }





  String date = server.arg("date");

  String time = server.arg("time");





  int year =

      date.substring(0, 4).toInt();



  int month =

      date.substring(5, 7).toInt();



  int day =

      date.substring(8, 10).toInt();





  int hour =

      time.substring(0, 2).toInt();



  int minute =

      time.substring(3, 5).toInt();



  int second =

      time.substring(6, 8).toInt();





  rtc.adjust(

    DateTime(

      year,

      month,

      day,

      hour,

      minute,

      second

    )

  );





  // ----------------------------------------------------------

  // Reset current alarm state during RTC setup

  // ----------------------------------------------------------



  if (alarmState == ALARM_RINGING ||

      alarmState == ALARM_ESCALATED) {



    stopAlarmOutput();

  }





  alarmState = ALARM_IDLE;



  activeAlarmIndex = -1;



  currentAlarmStage = 1;



  stage1State = STAGE1_IDLE;

  stage1Complete = false;

  stage1StartPending = false;

  stage1FastAlert = false;

  stage1BuzzerTurnOff();

  stage1AllLEDsOff();





  Serial.println("RTC synchronized.");



  Serial.print("New RTC time: ");



  Serial.print(year);

  Serial.print("-");

  Serial.print(month);

  Serial.print("-");

  Serial.print(day);



  Serial.print(" ");



  Serial.print(hour);

  Serial.print(":");

  Serial.print(minute);

  Serial.print(":");

  Serial.println(second);





  server.send(

    200,

    "text/plain",

    "RTC synchronized"

  );

}





// ============================================================

//                 ADD ALARM

// ============================================================



void handleAddAlarm() {



  if (!server.hasArg("time") ||

      !server.hasArg("daily")) {



    server.send(

      400,

      "text/plain",

      "Missing parameters"

    );



    return;

  }





  String time = server.arg("time");



  bool daily =

      server.arg("daily") == "1";





  int hour =

      time.substring(0, 2).toInt();



  int minute =

      time.substring(3, 5).toInt();





  int freeIndex = -1;





  for (int i = 0; i < MAX_ALARMS; i++) {



    if (alarms[i].hour < 0) {



      freeIndex = i;



      break;

    }

  }





  if (freeIndex == -1) {



    server.send(

      400,

      "text/plain",

      "Maximum alarms reached"

    );



    return;

  }





  alarms[freeIndex].hour = hour;

  alarms[freeIndex].minute = minute;



  alarms[freeIndex].enabled = true;

  alarms[freeIndex].daily = daily;



  alarms[freeIndex].lastTriggeredYear = 0;

  alarms[freeIndex].lastTriggeredMonth = 0;

  alarms[freeIndex].lastTriggeredDay = 0;





  saveAlarm(freeIndex);





  Serial.print("Alarm added: ");



  Serial.print(twoDigits(hour));



  Serial.print(":");



  Serial.print(twoDigits(minute));



  Serial.print(" ");



  Serial.println(

    daily ? "Daily" : "One-Time"

  );





  server.send(

    200,

    "text/plain",

    "Alarm added"

  );

}





// ============================================================

//                 DELETE ALARM

// ============================================================



void handleDeleteAlarm() {



  if (!server.hasArg("index")) {



    server.send(

      400,

      "text/plain",

      "Missing index"

    );



    return;

  }





  int index =

      server.arg("index").toInt();





  if (index < 0 ||

      index >= MAX_ALARMS) {



    server.send(

      400,

      "text/plain",

      "Invalid index"

    );



    return;

  }





  clearAlarm(index);





  server.send(

    200,

    "text/plain",

    "Alarm deleted"

  );

}





// ============================================================

//                 TOGGLE ALARM

// ============================================================



void handleToggleAlarm() {



  if (!server.hasArg("index")) {



    server.send(

      400,

      "text/plain",

      "Invalid index"

    );



    return;

  }





  int index =

      server.arg("index").toInt();





  if (index < 0 ||

      index >= MAX_ALARMS) {



    server.send(

      400,

      "text/plain",

      "Invalid index"

    );



    return;

  }





  if (alarms[index].hour < 0) {



    server.send(

      400,

      "text/plain",

      "Alarm does not exist"

    );



    return;

  }





  alarms[index].enabled =

      !alarms[index].enabled;





  saveAlarm(index);





  server.send(

    200,

    "text/plain",

    "Alarm toggled"

  );

}





// ============================================================

//                 STAGE 1 IMPLEMENTATION

// ============================================================



void setupStage1Hardware() {



  // ----------------------------------------------------------

  // 3 LEDs

  // ----------------------------------------------------------



  for (int i = 0; i < 3; i++) {



    pinMode(STAGE1_LED_PINS[i], OUTPUT);

    digitalWrite(STAGE1_LED_PINS[i], LOW);

  }





  // ----------------------------------------------------------

  // 3 SEQUENCE BUTTON INPUTS
  // ----------------------------------------------------------
  //
  // Pin mapping follows the supplied button test:
  //     BUTTON1 -> GPIO13
  //     BUTTON2 -> GPIO14
  //     BUTTON3 -> GPIO19
  //
  // INPUT_PULLUP means the button is active LOW:
  //     HIGH = released
  //     LOW  = pressed
  //
  // Keep the original debounced event detection. It is more
  // suitable for the Stage 1 sequence than continuously polling
  // button levels to drive the LEDs directly.
  // ----------------------------------------------------------



  for (int i = 0; i < 3; i++) {



    pinMode(STAGE1_BUTTON_PINS[i], INPUT_PULLUP);



    stage1LastRawButtonState[i] =

        digitalRead(STAGE1_BUTTON_PINS[i]);



    stage1StableButtonState[i] =

        stage1LastRawButtonState[i];



    stage1ButtonChangedMillis[i] = millis();

  }





  // ----------------------------------------------------------

  // ENTER

  // ----------------------------------------------------------



  pinMode(STAGE1_ENTER_PIN, INPUT_PULLUP);



  stage1LastRawButtonState[3] =

      digitalRead(STAGE1_ENTER_PIN);



  stage1StableButtonState[3] =

      stage1LastRawButtonState[3];



  stage1ButtonChangedMillis[3] = millis();





  // ----------------------------------------------------------

  // RESET

  // ----------------------------------------------------------



  pinMode(STAGE1_RESET_PIN, INPUT_PULLUP);



  stage1LastRawButtonState[4] =

      digitalRead(STAGE1_RESET_PIN);



  stage1StableButtonState[4] =

      stage1LastRawButtonState[4];



  stage1ButtonChangedMillis[4] = millis();





  stage1AllLEDsOff();



  Serial.println("Stage 1 hardware ready.");

}





void startStage1() {



  if (activeSessionId.length() > 0 && sessionStage1StartTime.length() == 0) {
    sessionStage1StartTime = rtcTimestamp();
    appendSessionCsvRow();
  }

  stage1StartPending = false;



  stage1AllLEDsOff();

  stage1BuzzerTurnOff();



  stage1Complete = false;

  stage1State = STAGE1_PLAYING_SEQUENCE;



  stage1Round = 1;

  stage1ConsecutiveSuccess = 0;

  stage1TotalFailures = 0;

  stage1InputCount = 0;



  stage1FastAlert = false;

  stage1WarningFlashCount = 0;

  stage1SweepIndex = 0;

  stage1SweepPosition = 0;

  stage1SweepRepeatCount = 0;

  stage1CurrentGlowingLED = -1;



  generateStage1Sequence();



  stage1PlaybackIndex = 0;

  stage1StateStartedMillis = millis();

  stage1BuzzerChangedMillis = millis();



  startStage1BackgroundBuzzer();



  Serial.println();

  Serial.println("======================================");

  Serial.println("STAGE 1 STARTED");

  Serial.println("======================================");

}





void updateStage1StartDelay() {



  if (!stage1StartPending) {

    return;

  }



  if (millis() - stage1StartPendingMillis <

      ALARM_TO_STAGE1_DELAY_MS) {

    return;

  }



  stage1StartPending = false;



  startStage1();

}





void updateStage1() {



  switch (stage1State) {



    case STAGE1_PLAYING_SEQUENCE:

      playStage1Sequence();

      updateStage1Buzzer();

      break;





    case STAGE1_WAITING_INPUT:



      // RESET = index 4

      if (stage1ReadButtonPressed(4)) {

        handleStage1Reset();

        return;

      }



      // BTN1..BTN3 = indexes 0..2

      for (int i = 0; i < 3; i++) {



        if (stage1ReadButtonPressed(i)) {

          handleStage1Button(i);

          break;

        }

      }



      // ENTER = index 3

      if (stage1ReadButtonPressed(3)) {

        handleStage1Enter();

      }



      checkStage1Inactivity();

      updateStage1Buzzer();



      break;





    case STAGE1_WRONG_WARNING:

      updateStage1WrongWarning();

      updateStage1Buzzer();

      break;





    case STAGE1_SUCCESS_SWEEP:

      updateStage1SuccessSweep();

      updateStage1Buzzer();

      break;





    case STAGE1_COMPLETE:

      stage1BuzzerTurnOff();

      break;





    case STAGE1_IDLE:

    default:

      break;

  }

}





// ============================================================

//                 SEQUENCE GENERATION

// ============================================================



void generateStage1Sequence() {



  bool valid = false;



  while (!valid) {



    // 3 LEDs → values 0, 1, 2

    for (int i = 0; i < STAGE1_SEQUENCE_LENGTH; i++) {

      stage1Sequence[i] = random(0, 3);

    }



    bool allSame = true;



    for (int i = 1; i < STAGE1_SEQUENCE_LENGTH; i++) {



      if (stage1Sequence[i] != stage1Sequence[0]) {

        allSame = false;

        break;

      }

    }



    if (allSame) {

      continue;

    }



    bool excessiveRun = false;

    int runLength = 1;



    for (int i = 1; i < STAGE1_SEQUENCE_LENGTH; i++) {



      if (stage1Sequence[i] == stage1Sequence[i - 1]) {

        runLength++;

      } else {

        runLength = 1;

      }



      if (runLength >= 3) {

        excessiveRun = true;

        break;

      }

    }



    if (!excessiveRun) {

      valid = true;

    }

  }



  Serial.print("New Stage 1 sequence: ");



  for (int i = 0; i < STAGE1_SEQUENCE_LENGTH; i++) {



    Serial.print(stage1Sequence[i] + 1);



    if (i < STAGE1_SEQUENCE_LENGTH - 1) {

      Serial.print(" ");

    }

  }



  Serial.println();

}





// ============================================================

//                 PLAY SEQUENCE

// ============================================================



void playStage1Sequence() {



  unsigned long elapsed =

      millis() - stage1StateStartedMillis;



  const unsigned long cycleTime =

      STAGE1_SEQUENCE_LED_ON_MS +

      STAGE1_SEQUENCE_LED_OFF_MS;



  unsigned long sequencePosition =

      elapsed / cycleTime;



  unsigned long withinCycle =

      elapsed % cycleTime;



  if (sequencePosition >= STAGE1_SEQUENCE_LENGTH) {



    stage1AllLEDsOff();

    beginStage1InputPhase();

    return;

  }



  int ledIndex =

      stage1Sequence[sequencePosition];



  if (withinCycle < STAGE1_SEQUENCE_LED_ON_MS) {

    stage1ShowOnlyLED(ledIndex);

  } else {

    stage1AllLEDsOff();

  }

}





// ============================================================

//                 BEGIN INPUT PHASE

// ============================================================



void beginStage1InputPhase() {



  stage1State = STAGE1_WAITING_INPUT;

  stage1InputCount = 0;

  resetStage1Input();



  stage1InactivityStartedMillis = millis();

  stage1FastAlert = false;



  stage1AllLEDsOff();



  Serial.println("Stage 1: waiting for user input.");

  Serial.println("Five-second inactivity grace period started.");

}





// ============================================================

//                 USER LED BUTTON

// ============================================================



void handleStage1Button(int buttonIndex) {



  if (buttonIndex < 0 || buttonIndex >= 3) {

    return;

  }



  if (stage1FastAlert) {

    stopStage1FastAlert();

  }



  if (stage1InputCount >= STAGE1_SEQUENCE_LENGTH) {

    return;

  }



  stage1UserInput[stage1InputCount] =

      buttonIndex;



  stage1InputCount++;



  stage1InactivityStartedMillis = millis();



  // The accepted button event illuminates its matching LED as
  // Stage 1 feedback. This intentionally remains event/state
  // based rather than a continuous button-to-LED mirror, because
  // the LEDs are shared with the Stage 1 sequence and animations.
  stage1ShowOnlyLED(buttonIndex);



  Serial.print("Input LED ");

  Serial.println(buttonIndex + 1);

}





// ============================================================

//                 ENTER / VALIDATE

// ============================================================



void handleStage1Enter() {



  if (stage1InputCount != STAGE1_SEQUENCE_LENGTH) {



    Serial.println(

        "ENTER ignored: sequence incomplete."

    );



    return;

  }



  bool correct = true;



  for (int i = 0; i < STAGE1_SEQUENCE_LENGTH; i++) {



    if (stage1UserInput[i] != stage1Sequence[i]) {

      correct = false;

      break;

    }

  }



  stage1AllLEDsOff();



  if (!correct) {



    stage1ConsecutiveSuccess = 0;

    stage1TotalFailures++;
    if (activeSessionId.length() > 0) { sessionPatternFailureCount++; appendSessionCsvRow(); }



    Serial.println();

    Serial.println("STAGE 1: WRONG ANSWER");

    Serial.println("Success streak reset to 0.");



    startStage1WrongWarning();



    return;

  }



  stage1ConsecutiveSuccess++;
  if (activeSessionId.length() > 0) { sessionPatternSuccessCount++; appendSessionCsvRow(); }



  Serial.println();

  Serial.println("STAGE 1: CORRECT");



  Serial.print("Consecutive success: ");

  Serial.print(stage1ConsecutiveSuccess);

  Serial.print(" / ");

  Serial.println(STAGE1_REQUIRED_CONSECUTIVE_SUCCESS);



  if (stage1ConsecutiveSuccess >=

      STAGE1_REQUIRED_CONSECUTIVE_SUCCESS) {



    startStage1SuccessSweep();

    return;

  }



  stage1Round++;



  generateStage1Sequence();



  stage1InputCount = 0;

  resetStage1Input();



  stage1State = STAGE1_PLAYING_SEQUENCE;

  stage1StateStartedMillis = millis();



  stage1FastAlert = false;



  startStage1BackgroundBuzzer();

}





// ============================================================

//                 RESET

// ============================================================



void handleStage1Reset() {



  // RESET never generates a new sequence.

  Serial.println("Stage 1 RESET: replaying the same sequence.");



  stage1InputCount = 0;

  resetStage1Input();



  stopStage1FastAlert();



  stage1AllLEDsOff();



  stage1State = STAGE1_PLAYING_SEQUENCE;

  stage1StateStartedMillis = millis();

  stage1InactivityStartedMillis = 0;



  startStage1BackgroundBuzzer();

}





// ============================================================

//                 INACTIVITY

// ============================================================



void checkStage1Inactivity() {



  if (stage1InputCount > 0 || stage1FastAlert) {

    return;

  }



  if (millis() - stage1InactivityStartedMillis >=

      STAGE1_INACTIVITY_GRACE_MS) {



    startStage1FastAlert();

  }

}





void startStage1FastAlert() {



  stage1FastAlert = true;

  stage1BuzzerChangedMillis = millis();

  stage1BuzzerOn = false;



  ledcWrite(BUZZER_PIN, 0);



  Serial.println(

      "Stage 1 inactivity: FAST ALERT started."

  );

}





void stopStage1FastAlert() {



  stage1FastAlert = false;

  stage1BuzzerChangedMillis = millis();



  stage1BuzzerOn = true;



  ledcWrite(

      BUZZER_PIN,

      STAGE_1_BUZZER_LEVEL

  );

}





// ============================================================

//                 STAGE 1 BACKGROUND BUZZER

// ============================================================



void startStage1BackgroundBuzzer() {



  stage1FastAlert = false;

  stage1BuzzerOn = true;

  stage1BuzzerChangedMillis = millis();



  ledcWrite(

      BUZZER_PIN,

      STAGE_1_BUZZER_LEVEL

  );

}





void updateStage1Buzzer() {



  unsigned long now = millis();



  if (stage1FastAlert) {



    unsigned long duration =

        stage1BuzzerOn

        ? STAGE1_FAST_ALERT_HIGH_MS

        : STAGE1_FAST_ALERT_LOW_MS;



    if (now - stage1BuzzerChangedMillis >= duration) {



      stage1BuzzerChangedMillis = now;

      stage1BuzzerOn = !stage1BuzzerOn;



      if (stage1BuzzerOn) {



        ledcWrite(

            BUZZER_PIN,

            STAGE_1_BUZZER_LEVEL

        );



      } else {



        ledcWrite(BUZZER_PIN, 0);

      }

    }



    return;

  }





  unsigned long duration =

      stage1BuzzerOn

      ? STAGE1_BACKGROUND_HIGH_MS

      : STAGE1_BACKGROUND_LOW_MS;



  if (now - stage1BuzzerChangedMillis >= duration) {



    stage1BuzzerChangedMillis = now;

    stage1BuzzerOn = !stage1BuzzerOn;



    if (stage1BuzzerOn) {



      ledcWrite(

          BUZZER_PIN,

          STAGE_1_BUZZER_LEVEL

      );



    } else {



      ledcWrite(BUZZER_PIN, 0);

    }

  }

}





void stage1BuzzerTurnOn() {



  stage1BuzzerOn = true;

  stage1BuzzerChangedMillis = millis();



  ledcWrite(

      BUZZER_PIN,

      STAGE_1_BUZZER_LEVEL

  );

}





void stage1BuzzerTurnOff() {



  stage1BuzzerOn = false;

  stage1BuzzerChangedMillis = millis();



  ledcWrite(BUZZER_PIN, 0);

}





// ============================================================

//                 WRONG ANSWER WARNING

// ============================================================



void startStage1WrongWarning() {



  stage1State = STAGE1_WRONG_WARNING;



  stage1WarningFlashCount = 0;

  stage1WarningLEDOn = true;

  stage1StateStartedMillis = millis();



  stage1FastAlert = false;



  for (int i = 0; i < 3; i++) {

    digitalWrite(STAGE1_LED_PINS[i], HIGH);

  }



  Serial.println(

      "Wrong answer warning: 3 LED flashes."

  );

}





void updateStage1WrongWarning() {



  unsigned long now = millis();



  unsigned long duration =

      stage1WarningLEDOn

      ? STAGE1_WRONG_WARNING_ON_MS

      : STAGE1_WRONG_WARNING_OFF_MS;



  if (now - stage1StateStartedMillis < duration) {

    return;

  }



  stage1StateStartedMillis = now;



  if (stage1WarningLEDOn) {



    stage1AllLEDsOff();

    stage1WarningLEDOn = false;



  } else {



    stage1WarningFlashCount++;



    if (stage1WarningFlashCount >=

        STAGE1_WRONG_WARNING_FLASHES) {



      stage1AllLEDsOff();



      // Wrong answer -> NEW sequence.

      stage1Round++;



      generateStage1Sequence();



      stage1InputCount = 0;

      resetStage1Input();



      stage1FastAlert = false;



      stage1State = STAGE1_PLAYING_SEQUENCE;

      stage1StateStartedMillis = millis();



      startStage1BackgroundBuzzer();



      Serial.println(

          "New sequence generated after wrong answer."

      );



      return;

    }



    for (int i = 0; i < 3; i++) {

      digitalWrite(STAGE1_LED_PINS[i], HIGH);

    }



    stage1WarningLEDOn = true;

  }

}





// ============================================================

//                 SUCCESS SWEEP

// ============================================================



void startStage1SuccessSweep() {



  stage1State = STAGE1_SUCCESS_SWEEP;



  stage1SweepIndex = 0;

  stage1SweepPosition = 0;

  stage1SweepRepeatCount = 0;

  stage1StateStartedMillis = millis();



  stage1AllLEDsOff();



  // Start at LED1.

  digitalWrite(

      STAGE1_LED_PINS[0],

      HIGH

  );



  stage1CurrentGlowingLED = 0;



  Serial.println();

  Serial.println("======================================");

  Serial.println("STAGE 1 SUCCESS");

  Serial.println("Wake verification challenge completed.");

  Serial.println("Success sweep: 1-2-3-2-1");

  Serial.print("Sweep repeats: ");

  Serial.println(STAGE1_SUCCESS_SWEEP_REPEATS);

  Serial.println("Transition: 500 ms");

  Serial.println("======================================");

}





void updateStage1SuccessSweep() {



  if (millis() - stage1StateStartedMillis <

      STAGE1_SUCCESS_LED_DELAY_MS) {

    return;

  }



  stage1StateStartedMillis = millis();



  // 3-LED sweep:

  // 1 -> 2 -> 3 -> 2 -> 1



  const int sweepSequence[5] = {

    0, 1, 2, 1, 0

  };



  stage1SweepPosition++;



  if (stage1SweepPosition >= 5) {



    stage1SweepPosition = 0;

    stage1SweepRepeatCount++;



    if (stage1SweepRepeatCount >=

        STAGE1_SUCCESS_SWEEP_REPEATS) {



      stage1AllLEDsOff();



      completeStage1();

      return;

    }

  }



  int nextLED =

      sweepSequence[stage1SweepPosition];



  stage1AllLEDsOff();



  digitalWrite(

      STAGE1_LED_PINS[nextLED],

      HIGH

  );



  stage1CurrentGlowingLED = nextLED;

}





// ============================================================

//                 COMPLETE STAGE 1

// ============================================================



void completeStage1() {



  stage1FailureBeepActive = false;
  stage1FailureBeepOn = false;

  sessionStage1EndTime = rtcTimestamp();
  sessionStage1Result = "PASS";
  appendSessionCsvRow();

  stage1State = STAGE1_COMPLETE;

  stage1Complete = true;

  stage1FastAlert = false;



  stage1BuzzerTurnOff();

  stage1AllLEDsOff();



  Serial.println();

  Serial.println("======================================");

  Serial.println("STAGE 1 COMPLETE");

  Serial.println("Alarm cycle cleared.");

  Serial.println("Ready for PHASE 2.");

  Serial.println("======================================");



  // Stage 2 begins only after Stage 1 has completed successfully.
  startStage2();

}





// ============================================================

//                 LED HELPERS

// ============================================================



void stage1AllLEDsOff() {



  for (int i = 0; i < 3; i++) {



    digitalWrite(

        STAGE1_LED_PINS[i],

        LOW

    );

  }



  stage1CurrentGlowingLED = -1;

}





void stage1SetLED(int index, bool state) {



  if (index < 0 || index >= 3) {

    return;

  }



  digitalWrite(

      STAGE1_LED_PINS[index],

      state ? HIGH : LOW

  );



  if (state) {

    stage1CurrentGlowingLED = index;

  } else if (stage1CurrentGlowingLED == index) {

    stage1CurrentGlowingLED = -1;

  }

}





void stage1ShowOnlyLED(int index) {



  stage1AllLEDsOff();

  stage1SetLED(index, true);

}





// ============================================================

//                 BUTTON DEBOUNCE

// ============================================================



bool stage1ReadButtonPressed(int index) {



  if (index < 0 || index >= 5) {

    return false;

  }



  const int pin =

      (index < 3)

      ? STAGE1_BUTTON_PINS[index]

      : (index == 3

         ? STAGE1_ENTER_PIN

         : STAGE1_RESET_PIN);



  // The supplied standalone button code treats LOW as pressed.
  // Preserve that same active-LOW interpretation here, while
  // retaining the original firmware's 50 ms debounce.
  int rawState = digitalRead(pin);



  if (rawState != stage1LastRawButtonState[index]) {



    stage1ButtonChangedMillis[index] = millis();

    stage1LastRawButtonState[index] = rawState;

  }



  if (millis() - stage1ButtonChangedMillis[index] >=

      STAGE1_BUTTON_DEBOUNCE_MS) {



    if (rawState != stage1StableButtonState[index]) {



      stage1StableButtonState[index] = rawState;



      if (stage1StableButtonState[index] == LOW) {

        return true;

      }

    }

  }



  return false;

}





// ============================================================

//                 RESET INPUT BUFFER

// ============================================================



void resetStage1Input() {



  for (int i = 0; i < STAGE1_SEQUENCE_LENGTH; i++) {

    stage1UserInput[i] = -1;

  }

}





// ============================================================

//                 STAGE 1 DASHBOARD TEXT

// ============================================================



String getStage1StateText() {



  switch (stage1State) {



    case STAGE1_IDLE:

      return "IDLE";



    case STAGE1_PLAYING_SEQUENCE:

      return "PLAYING SEQUENCE";



    case STAGE1_WAITING_INPUT:

      return stage1FastAlert

             ? "FAST ALERT - INACTIVE"

             : "WAITING FOR INPUT";



    case STAGE1_WRONG_WARNING:

      return "WRONG - WARNING";



    case STAGE1_SUCCESS_SWEEP:

      return "SUCCESS SWEEP";



    case STAGE1_COMPLETE:

      return "COMPLETE / READY FOR PHASE 2";



    default:

      return "-";

  }

}





String getStage1BuzzerText() {



  if (stage1State == STAGE1_IDLE ||

      stage1State == STAGE1_COMPLETE) {



    return "OFF";

  }



  if (stage1FastAlert) {

    return "FAST ALERT";

  }



  return stage1BuzzerOn

         ? "BACKGROUND ON"

         : "BACKGROUND OFF";

}





String getStage1InputText() {



  if (stage1InputCount == 0) {

    return "-";

  }



  String result = "";



  for (int i = 0; i < stage1InputCount; i++) {



    result += String(stage1UserInput[i] + 1);



    if (i < stage1InputCount - 1) {

      result += " ";

    }

  }



  return result;

}





String getStage1ProgressText() {



  if (stage1State == STAGE1_COMPLETE) {

    return "Required successful sequences completed";

  }



  if (stage1State == STAGE1_PLAYING_SEQUENCE) {

    return "Observe sequence";

  }



  if (stage1State == STAGE1_WRONG_WARNING) {

    return "Warning flash";

  }



  if (stage1State == STAGE1_SUCCESS_SWEEP) {

    return "Wake verification passed";

  }



  return String(stage1InputCount)

         + " / "

         + String(STAGE1_SEQUENCE_LENGTH)

         + " entered";

}

// ============================================================
//                 STAGE 2 RADAR IMPLEMENTATION
// ============================================================

void setupStage2Radar() {
  pinMode(RADAR_OUT_PIN, INPUT);
  radarSerial.begin(RADAR_BAUD_RATE, SERIAL_8N1, RADAR_RX_PIN, RADAR_TX_PIN);
  radarReady = radar.begin();
  if (radarReady) {
    Serial.println("LD2410C radar initialized on UART2 (GPIO16/17).");
  } else {
    Serial.println("WARNING: LD2410C radar initialization failed.");
    Serial.println("Stage 2 will use bounded invalid-sensor handling.");
  }
}

void startStage2() {
  if (activeSessionId.length() > 0) { sessionStage2StartTime = rtcTimestamp(); appendSessionCsvRow(); }

  stage3State = STAGE3_INACTIVE;
  stage3ConsecutivePasses = 0;
  stage3LastResult = "WAITING FOR STAGE 2";

  stage2SessionStartedMillis = millis();
  stage2State = STAGE2_RANDOM_WAIT;
  stage2ConsecutivePasses = 0;
  stage2EvaluationNumber = 0;
  stage2InvalidRecheckUsed = false;
  stage2DeadlineEvaluationAllowed = false;
  stage2LateRecoveryEligible = false;
  stage2LastResult = "NOT RUN";
  stage2LastSampleCount = 0;
  stage2LastPresenceSamples = 0;
  stage2LastMovingSamples = 0;
  stage2LastStationarySamples = 0;
  stage2LastBothSamples = 0;
  stage2LastTransitions = 0;
  stage2LastPresenceRatio = 0.0f;
  stage2LastMovingRatio = 0.0f;
  stage2LastStationaryRatio = 0.0f;
  scheduleStage2Wait();
  resetStage2EvaluationStats();

  Serial.println();
  Serial.println("======================================");
  Serial.println("STAGE 2 STARTED - RADAR VERIFICATION");
  Serial.println("Session deadline: 60 minutes.");
  Serial.println("Requirement: 6 consecutive valid 3-minute passes.");
  Serial.print("Initial randomized wait (minutes): ");
  Serial.println(stage2WaitDurationMs / 60000UL);
  Serial.println("======================================");
}

void scheduleStage2Wait() {
  // Adaptive scheduling only changes wait duration, never pass criteria.
  unsigned long lowMinutes;
  unsigned long highMinutes;

  if (stage2ConsecutivePasses >= 3) {
    lowMinutes = 6;
    highMinutes = 8;
  } else if (stage2ConsecutivePasses >= 1) {
    lowMinutes = 4;
    highMinutes = 7;
  } else {
    lowMinutes = 3;
    highMinutes = 5;
  }

  unsigned long selectedMinutes =
      lowMinutes + (unsigned long)random(0, (long)(highMinutes - lowMinutes + 1));
  stage2WaitDurationMs = selectedMinutes * 60UL * 1000UL;
  stage2State = STAGE2_RANDOM_WAIT;
  stage2StateStartedMillis = millis();

  unsigned long elapsed = stage2StateStartedMillis - stage2SessionStartedMillis;
  stage2LateRecoveryEligible =
      elapsed >= (STAGE2_SESSION_MS - STAGE2_LATE_RECOVERY_WINDOW_MS);

  Serial.print("Adaptive randomized wait: ");
  Serial.print(selectedMinutes);
  Serial.println(" minute(s).");
  if (stage2LateRecoveryEligible) {
    Serial.println("Late-session recovery eligibility is active.");
  }
}

void updateStage2() {
  if (stage2State == STAGE2_INACTIVE) return;

  unsigned long now = millis();
  unsigned long sessionElapsed = now - stage2SessionStartedMillis;
  if (sessionElapsed >= (STAGE2_SESSION_MS - STAGE2_LATE_RECOVERY_WINDOW_MS)) {
    stage2LateRecoveryEligible = true;
  }

  // At minute 60, only an evaluation already in progress may finish.
  if (sessionElapsed >= STAGE2_SESSION_MS) {
    if (stage2State == STAGE2_EVALUATING) {
      if (!stage2DeadlineEvaluationAllowed) {
        stage2DeadlineEvaluationAllowed = true;
        Serial.println("Stage 2 reached the 60-minute deadline during evaluation.");
        Serial.println("Allowing this one bounded evaluation to finish.");
      }
    } else {
      handleStage2Deadline();
      return;
    }
  }

  if (stage2State == STAGE2_RANDOM_WAIT) {
    if (now - stage2StateStartedMillis >= stage2WaitDurationMs) {
      if (now - stage2SessionStartedMillis >= STAGE2_SESSION_MS) {
        handleStage2Deadline();
      } else {
        beginStage2Evaluation();
      }
    }
    return;
  }

  if (stage2State == STAGE2_INVALID_RECHECK_WAIT) {
    if (now - stage2StateStartedMillis >= STAGE2_INVALID_RECHECK_WAIT_MS) {
      if (now - stage2SessionStartedMillis >= STAGE2_SESSION_MS) {
        handleStage2Deadline();
      } else {
        Serial.println("Starting the single bounded sensor-data recheck.");
        beginStage2Evaluation();
      }
    }
    return;
  }

  if (stage2State != STAGE2_EVALUATING) return;

  if (now - stage2LastSampleMillis >= STAGE2_SAMPLE_INTERVAL_MS) {
    stage2LastSampleMillis = now;
    sampleStage2Radar();
  }

  if (now - stage2EvaluationStartedMillis < STAGE2_EVALUATION_MS) return;

  captureStage2EvaluationStats();

  if (!stage2EvaluationDataValid()) {
    stage2LastResult = "INVALID SENSOR DATA";
    if (activeSessionId.length() > 0) {
      sessionStage2SensorErrorCount++;
      appendRadarCsvRow(2, ++stage2WindowIndex, stage2CurrentWindowStartTime,
                        rtcTimestamp(), stage2SampleCount, stage2MovingSamples,
                        stage2StationarySamples,
                        stage2MovingSamples ? (float)stage2MovingEnergySum / stage2MovingSamples : 0.0f,
                        stage2StationarySamples ? (float)stage2StationaryEnergySum / stage2StationarySamples : 0.0f,
                        stage2MovingEnergyMax, stage2StationaryEnergyMax,
                        "SENSOR_ERROR", radarReady ? 1 : stage2SampleCount);
      appendSessionCsvRow();
    }
    Serial.println();
    Serial.println("STAGE 2 EVALUATION INCONCLUSIVE: sensor data invalid/insufficient.");
    Serial.println("This does not count as a pass or behavioural failure.");

    if (millis() - stage2SessionStartedMillis >= STAGE2_SESSION_MS) {
      handleStage2Deadline();
      return;
    }

    if (!stage2InvalidRecheckUsed) {
      stage2InvalidRecheckUsed = true;
      stage2State = STAGE2_INVALID_RECHECK_WAIT;
      stage2StateStartedMillis = millis();
      resetStage2EvaluationStats();
      Serial.println("One 30-second bounded sensor recheck has been scheduled.");
      return;
    }

    Serial.println("The single sensor recheck also failed; ending Stage 2 safely.");
    failStage2AndRestartStage1("SENSOR INVALID");
    return;
  }

  bool passed = stage2EvaluationPassed();
  stage2LastResult = passed ? "PASS" : "FAIL";
  if (activeSessionId.length() > 0) {
    if (passed) sessionStage2PassCount++;
    else sessionStage2FailCount++;
    appendRadarCsvRow(2, ++stage2WindowIndex, stage2CurrentWindowStartTime,
                      rtcTimestamp(), stage2SampleCount, stage2MovingSamples,
                      stage2StationarySamples,
                      stage2MovingSamples ? (float)stage2MovingEnergySum / stage2MovingSamples : 0.0f,
                      stage2StationarySamples ? (float)stage2StationaryEnergySum / stage2StationarySamples : 0.0f,
                      stage2MovingEnergyMax, stage2StationaryEnergyMax,
                      passed ? "PASS" : "FAIL", radarReady ? 0 : stage2SampleCount);
    appendSessionCsvRow();
  }
  stage2EvaluationNumber++;
  logStage2Evaluation(passed);

  if (passed) {
    if (stage2ConsecutivePasses < STAGE2_REQUIRED_CONSECUTIVE_PASSES) {
      stage2ConsecutivePasses++;
    }
    Serial.print("Consecutive valid passes: ");
    Serial.print(stage2ConsecutivePasses);
    Serial.print(" / ");
    Serial.println(STAGE2_REQUIRED_CONSECUTIVE_PASSES);
  } else {
    stage2ConsecutivePasses = 0;
    Serial.println("Valid behavioural failure: consecutive-pass streak reset to 0.");
  }

  if (stage2ConsecutivePasses >= STAGE2_REQUIRED_CONSECUTIVE_PASSES) {
    finishStage2();
    return;
  }

  if (millis() - stage2SessionStartedMillis >= STAGE2_SESSION_MS) {
    handleStage2Deadline();
    return;
  }

  resetStage2EvaluationStats();
  scheduleStage2Wait();
}

void captureStage2EvaluationStats() {
  stage2LastSampleCount = stage2SampleCount;
  stage2LastPresenceSamples = stage2PresenceSamples;
  stage2LastMovingSamples = stage2MovingSamples;
  stage2LastStationarySamples = stage2StationarySamples;
  stage2LastBothSamples = stage2BothSamples;
  stage2LastTransitions = stage2Transitions;
  stage2LastPresenceRatio = stage2SampleCount ?
      100.0f * stage2PresenceSamples / stage2SampleCount : 0.0f;
  stage2LastMovingRatio = stage2SampleCount ?
      100.0f * stage2MovingSamples / stage2SampleCount : 0.0f;
  stage2LastStationaryRatio = stage2SampleCount ?
      100.0f * stage2StationarySamples / stage2SampleCount : 0.0f;
}

void logStage2Evaluation(bool passed) {
  Serial.println();
  Serial.println("---------- RADAR EVALUATION ----------");
  Serial.print("Samples: "); Serial.println(stage2SampleCount);
  Serial.print("Presence samples: "); Serial.println(stage2PresenceSamples);
  Serial.print("Moving-only samples: "); Serial.println(stage2MovingSamples);
  Serial.print("Stationary-only samples: "); Serial.println(stage2StationarySamples);
  Serial.print("Both moving and stationary flags active (exclusive category): "); Serial.println(stage2BothSamples);
  Serial.print("Activity transitions: "); Serial.println(stage2Transitions);
  Serial.print("Presence ratio: "); Serial.print(stage2LastPresenceRatio, 1); Serial.println("%");
  Serial.print("Moving ratio: "); Serial.print(stage2LastMovingRatio, 1); Serial.println("%");
  Serial.print("Stationary ratio: "); Serial.print(stage2LastStationaryRatio, 1); Serial.println("%");
  Serial.print("Result: "); Serial.println(passed ? "PASS" : "FAIL");
}

void beginStage2Evaluation() {
  stage2CurrentWindowStartTime = rtcTimestamp();

  stage2State = STAGE2_EVALUATING;
  stage2EvaluationStartedMillis = millis();
  stage2LastSampleMillis = millis();
  resetStage2EvaluationStats();
  Serial.println("Stage 2 evaluation started: sampling radar for 3 minutes.");
}

void resetStage2EvaluationStats() {
  stage2SampleCount = 0;
  stage2PresenceSamples = 0;
  stage2MovingSamples = 0;
  stage2StationarySamples = 0;
  stage2BothSamples = 0;
  stage2Transitions = 0;
  stage2MovingEnergySum = 0;
  stage2StationaryEnergySum = 0;
  stage2MovingEnergyMax = 0;
  stage2StationaryEnergyMax = 0;
  stage2PreviousActivity = 0;
  stage2HavePreviousActivity = false;
}

void sampleStage2Radar() {
  stage2SampleCount++;

  bool presence = radarReady && radar.presenceDetected();
  bool moving = radarReady && radar.movingTargetDetected();
  bool stationary = radarReady && radar.stationaryTargetDetected();
  uint8_t movingEnergy = (radarReady && moving) ? radar.movingTargetSignal() : 0;
  uint8_t stationaryEnergy = (radarReady && stationary) ? radar.stationaryTargetSignal() : 0;
  if (moving) {
    stage2MovingEnergySum += movingEnergy;
    if (movingEnergy > stage2MovingEnergyMax) stage2MovingEnergyMax = movingEnergy;
  }
  if (stationary) {
    stage2StationaryEnergySum += stationaryEnergy;
    if (stationaryEnergy > stage2StationaryEnergyMax) stage2StationaryEnergyMax = stationaryEnergy;
  }

  if (presence) stage2PresenceSamples++;

  // Classify each sample into exactly ONE mutually exclusive category:
  // 0 = neither moving nor stationary
  // 1 = moving only
  // 2 = stationary only
  // 3 = both moving and stationary flags active simultaneously
  // When both flags are active, increment ONLY the dedicated both counter.
  // This preserves simultaneous sensor detections without double-counting
  // either the moving-only or stationary-only category.
  uint8_t activity = 0;
  if (moving && stationary) {
    stage2BothSamples++;
    activity = 3;
  } else if (moving) {
    stage2MovingSamples++;
    activity = 1;
  } else if (stationary) {
    stage2StationarySamples++;
    activity = 2;
  }

  if (stage2HavePreviousActivity && activity != stage2PreviousActivity &&
      stage2Transitions < 65535) {
    stage2Transitions++;
  }
  stage2PreviousActivity = activity;
  stage2HavePreviousActivity = true;
  stage2LastPresence = presence;
  stage2LastMoving = moving;
  stage2LastStationary = stationary;
}

bool stage2EvaluationDataValid() {
  // The library does not expose an explicit fresh-frame validity accessor; use radar initialization
  // and minimum sample coverage as the bounded validity check.
  return radarReady && stage2SampleCount >= STAGE2_MIN_VALID_SAMPLES;
}

bool stage2EvaluationPassed() {
  if (!stage2EvaluationDataValid() || stage2SampleCount == 0) return false;

  float presenceRatio = (float)stage2PresenceSamples / stage2SampleCount;
  float movingRatio = (float)stage2MovingSamples / stage2SampleCount;
  float stationaryRatio = (float)stage2StationarySamples / stage2SampleCount;

  if (presenceRatio < STAGE2_MIN_PRESENCE_RATIO) return false;

  bool movementEvidence = movingRatio >= STAGE2_MIN_MOVING_RATIO;
  bool transitionEvidence = stage2Transitions >= STAGE2_MIN_TRANSITIONS;
  bool stationaryEvidence = stationaryRatio >= STAGE2_MIN_STATIONARY_RATIO;

  return movementEvidence && (transitionEvidence || stationaryEvidence);
}

void handleStage2Deadline() {
  Serial.println();
  Serial.println("STAGE 2 DEADLINE REACHED.");
  Serial.print("Consecutive valid passes: ");
  Serial.print(stage2ConsecutivePasses);
  Serial.print(" / ");
  Serial.println(STAGE2_REQUIRED_CONSECUTIVE_PASSES);

  if (stage2ConsecutivePasses >= STAGE2_REQUIRED_CONSECUTIVE_PASSES) {
    finishStage2();
  } else {
    Serial.println("Requirement not achieved. Returning directly to Stage 1; LDR will not repeat.");
    failStage2AndRestartStage1("DEADLINE");
  }
}

void failStage2AndRestartStage1(const char* reason) {
  Serial.print("STAGE 2 ENDED: ");
  Serial.println(reason);
  Serial.println("Restarting Stage 1 directly; LDR/night check will not repeat.");
  sessionStage2EndTime = rtcTimestamp();
  sessionFailureStage = "STAGE 2";
  sessionFailureReason = String(reason);
  appendSessionCsvRow();

  stage2State = STAGE2_INACTIVE;
  stage2ConsecutivePasses = 0;
  stage3State = STAGE3_INACTIVE;
  stage1StartPending = false;
  stage1FailureBeepActive = true;
  stage1FailureBeepOn = true;
  stage1FailureBeepChangedMillis = millis();
  startStage1();
}

void finishStage2() {
  sessionStage2EndTime = rtcTimestamp();
  appendSessionCsvRow();

  stage2State = STAGE2_INACTIVE;
  stage1State = STAGE1_IDLE;
  stage1Complete = false;
  stage1AllLEDsOff();
  stage1BuzzerTurnOff();
  stage2LastResult = "STAGE 2 COMPLETE";
  Serial.println();
  Serial.println("======================================");
  Serial.println("STAGE 2 COMPLETE");
  Serial.println("Six consecutive valid radar evaluations achieved.");
  Serial.println("No completion beep; starting Stage 3 silently.");
  Serial.println("======================================");
  startStage3();
}

String getStage2StateText() {
  switch (stage2State) {
    case STAGE2_INACTIVE:
      if (stage2LastResult == "STAGE 2 COMPLETE") {
        return stage3State == STAGE3_INACTIVE ? "COMPLETE" : "COMPLETE / STAGE 3 ACTIVE";
      }
      return "INACTIVE";
    case STAGE2_RANDOM_WAIT: return "RANDOM WAIT";
    case STAGE2_EVALUATING: return "EVALUATING RADAR";
    case STAGE2_INVALID_RECHECK_WAIT: return "SENSOR RECHECK WAIT";
    default: return "-";
  }
}

String getStage2ProgressText() {
  return String(stage2ConsecutivePasses) + " / " +
         String(STAGE2_REQUIRED_CONSECUTIVE_PASSES) +
         " consecutive valid passes";
}

// ============================================================
//                 STAGE 3 RADAR IMPLEMENTATION
// ============================================================

void startStage3() {
  sessionStage3StartTime = rtcTimestamp();
  appendSessionCsvRow();

  stage3SessionStartedMillis = millis();
  stage3State = STAGE3_RANDOM_WAIT;
  stage3ConsecutivePasses = 0;
  stage3EvaluationNumber = 0;
  stage3InvalidRecheckUsed = false;
  stage3DeadlineEvaluationAllowed = false;
  stage3LastResult = "IN PROGRESS";
  resetStage2EvaluationStats();
  scheduleStage3Wait();

  Serial.println();
  Serial.println("======================================");
  Serial.println("STAGE 3 STARTED - EXTENDED RADAR VERIFICATION");
  Serial.println("Stage 3 deadline: 2 hours.");
  Serial.println("Six consecutive valid 3-minute evaluations are required.");
  Serial.println("Randomized wait between evaluation windows: 10-15 minutes.");
  Serial.println("No buzzer beep at Stage 2 completion or Stage 3 start.");
  Serial.println("======================================");
}

void scheduleStage3Wait() {
  unsigned long minMinutes = STAGE3_MIN_WAIT_MS / 60000UL;
  unsigned long maxMinutes = STAGE3_MAX_WAIT_MS / 60000UL;
  unsigned long selectedMinutes = minMinutes +
      (unsigned long)random(0, (long)(maxMinutes - minMinutes + 1));
  stage3WaitDurationMs = selectedMinutes * 60000UL;
  stage3State = STAGE3_RANDOM_WAIT;
  stage3StateStartedMillis = millis();
  Serial.print("Stage 3 randomized wait: ");
  Serial.print(selectedMinutes);
  Serial.println(" minute(s).");
}

void updateStage3() {
  if (stage3State == STAGE3_INACTIVE) return;

  unsigned long now = millis();
  unsigned long elapsed = now - stage3SessionStartedMillis;

  // At the deadline, only an evaluation already underway is allowed to finish.
  if (elapsed >= STAGE3_SESSION_MS) {
    if (stage3State == STAGE3_EVALUATING) {
      if (!stage3DeadlineEvaluationAllowed) {
        stage3DeadlineEvaluationAllowed = true;
        Serial.println("Stage 3 reached its deadline during an evaluation; allowing it to finish.");
      }
    } else {
      failStage3AndRestartStage1("DEADLINE");
      return;
    }
  }

  if (stage3State == STAGE3_RANDOM_WAIT) {
    if (now - stage3StateStartedMillis >= stage3WaitDurationMs) {
      if (now - stage3SessionStartedMillis >= STAGE3_SESSION_MS) {
        failStage3AndRestartStage1("DEADLINE BEFORE NEXT EVALUATION");
      } else {
        beginStage3Evaluation();
      }
    }
    return;
  }

  if (stage3State == STAGE3_INVALID_RECHECK_WAIT) {
    if (now - stage3StateStartedMillis >= STAGE2_INVALID_RECHECK_WAIT_MS) {
      if (now - stage3SessionStartedMillis >= STAGE3_SESSION_MS) {
        failStage3AndRestartStage1("DEADLINE DURING SENSOR RECHECK WAIT");
      } else {
        Serial.println("Stage 3 starting its single bounded sensor-data recheck.");
        beginStage3Evaluation();
      }
    }
    return;
  }

  if (stage3State != STAGE3_EVALUATING) return;

  if (now - stage3LastSampleMillis >= STAGE2_SAMPLE_INTERVAL_MS) {
    stage3LastSampleMillis = now;
    sampleStage2Radar();
  }

  if (now - stage3EvaluationStartedMillis < STAGE3_EVALUATION_MS) return;

  captureStage2EvaluationStats();

  if (!stage2EvaluationDataValid()) {
    stage3LastResult = "INVALID SENSOR DATA";
    if (activeSessionId.length() > 0) {
      sessionStage3SensorErrorCount++;
      appendRadarCsvRow(3, ++stage3WindowIndex, stage3CurrentWindowStartTime,
                        rtcTimestamp(), stage2SampleCount, stage2MovingSamples,
                        stage2StationarySamples,
                        stage2MovingSamples ? (float)stage2MovingEnergySum / stage2MovingSamples : 0.0f,
                        stage2StationarySamples ? (float)stage2StationaryEnergySum / stage2StationarySamples : 0.0f,
                        stage2MovingEnergyMax, stage2StationaryEnergyMax,
                        "SENSOR_ERROR", radarReady ? 1 : stage2SampleCount);
      appendSessionCsvRow();
    }
    Serial.println("Stage 3 evaluation inconclusive: sensor data invalid/insufficient.");
    if (now - stage3SessionStartedMillis >= STAGE3_SESSION_MS) {
      failStage3AndRestartStage1("DEADLINE WITH INVALID SENSOR DATA");
      return;
    }
    if (!stage3InvalidRecheckUsed) {
      stage3InvalidRecheckUsed = true;
      stage3State = STAGE3_INVALID_RECHECK_WAIT;
      stage3StateStartedMillis = now;
      resetStage2EvaluationStats();
      Serial.println("One 30-second bounded Stage 3 sensor recheck has been scheduled.");
      return;
    }
    failStage3AndRestartStage1("SENSOR INVALID");
    return;
  }

  bool passed = stage2EvaluationPassed();
  stage3LastResult = passed ? "PASS" : "FAIL";
  stage3EvaluationNumber++;
  if (activeSessionId.length() > 0) {
    if (passed) sessionStage3PassCount++;
    else sessionStage3FailCount++;
    appendRadarCsvRow(3, ++stage3WindowIndex, stage3CurrentWindowStartTime,
                      rtcTimestamp(), stage2SampleCount, stage2MovingSamples,
                      stage2StationarySamples,
                      stage2MovingSamples ? (float)stage2MovingEnergySum / stage2MovingSamples : 0.0f,
                      stage2StationarySamples ? (float)stage2StationaryEnergySum / stage2StationarySamples : 0.0f,
                      stage2MovingEnergyMax, stage2StationaryEnergyMax,
                      passed ? "PASS" : "FAIL", radarReady ? 0 : stage2SampleCount);
  }
  logStage2Evaluation(passed);
  Serial.print("Stage 3 evaluation number: ");
  Serial.println(stage3EvaluationNumber);

  if (passed) {
    if (stage3ConsecutivePasses < STAGE3_REQUIRED_CONSECUTIVE_PASSES) {
      stage3ConsecutivePasses++;
    }
  } else {
    stage3ConsecutivePasses = 0;
    Serial.println("Stage 3 behavioural failure: consecutive-pass streak reset to 0.");
  }

  Serial.print("Stage 3 consecutive passes: ");
  Serial.print(stage3ConsecutivePasses);
  Serial.print(" / ");
  Serial.println(STAGE3_REQUIRED_CONSECUTIVE_PASSES);

  if (stage3ConsecutivePasses >= STAGE3_REQUIRED_CONSECUTIVE_PASSES) {
    finishStage3();
    return;
  }

  if (now - stage3SessionStartedMillis >= STAGE3_SESSION_MS) {
    failStage3AndRestartStage1("DEADLINE");
    return;
  }

  resetStage2EvaluationStats();
  scheduleStage3Wait();
}

void beginStage3Evaluation() {
  stage3CurrentWindowStartTime = rtcTimestamp();

  stage3State = STAGE3_EVALUATING;
  stage3EvaluationStartedMillis = millis();
  stage3LastSampleMillis = millis();
  resetStage2EvaluationStats();
  Serial.println("Stage 3 evaluation started: sampling radar for 3 minutes.");
}

void finishStage3() {
  sessionStage3EndTime = rtcTimestamp();
  appendSessionCsvRow();
  finishStoredSession("SUCCESS");

  stage3State = STAGE3_INACTIVE;
  stage3LastResult = "STAGE 3 COMPLETE";
  stage1FailureBeepActive = false;
  stage1FailureBeepOn = false;
  stage1BuzzerTurnOff();
  Serial.println();
  Serial.println("======================================");
  Serial.println("STAGE 3 COMPLETE");
  Serial.println("Six consecutive valid radar evaluations achieved.");
  Serial.println("No completion beep is emitted.");
  Serial.println("======================================");
}

void failStage3AndRestartStage1(const char* reason) {
  Serial.print("STAGE 3 ENDED: ");
  Serial.println(reason);
  Serial.println("Requirement not achieved. Returning directly to Stage 1; LDR will not repeat.");
  sessionStage3EndTime = rtcTimestamp();
  appendSessionCsvRow();
  finishStoredSession("FAILED", "STAGE 3", String(reason));

  stage3State = STAGE3_INACTIVE;
  stage3ConsecutivePasses = 0;
  stage3LastResult = String("FAILED: ") + reason;
  stage2State = STAGE2_INACTIVE;
  stage1StartPending = false;
  stage1FailureBeepActive = true;
  stage1FailureBeepOn = true;
  stage1FailureBeepChangedMillis = millis();
  startStage1();
}

String getStage3StateText() {
  switch (stage3State) {
    case STAGE3_INACTIVE:
      if (stage3LastResult == "STAGE 3 COMPLETE") return "COMPLETE";
      if (stage3LastResult == "WAITING FOR STAGE 2") return "WAITING FOR STAGE 2";
      if (stage3LastResult.startsWith("FAILED")) return "FAILED / RETURNED TO STAGE 1";
      return "INACTIVE";
    case STAGE3_RANDOM_WAIT: return "RANDOM WAIT (10-15 MIN)";
    case STAGE3_EVALUATING: return "EVALUATING RADAR";
    case STAGE3_INVALID_RECHECK_WAIT: return "SENSOR RECHECK WAIT";
    default: return "-";
  }
}

String getStage3ProgressText() {
  return String(stage3ConsecutivePasses) + " / " +
         String(STAGE3_REQUIRED_CONSECUTIVE_PASSES) +
         " consecutive valid passes";
}

void updateStage1FailureBuzzer() {
  if (!stage1FailureBeepActive) return;

  // Stop the failure cadence once Stage 1 is complete or no longer active.
  if (stage1State == STAGE1_IDLE || stage1State == STAGE1_COMPLETE) {
    stage1FailureBeepActive = false;
    stage1FailureBeepOn = false;
    buzzerOff();
    return;
  }

  unsigned long now = millis();
  if (now - stage1FailureBeepChangedMillis >= STAGE1_FAILURE_BEEP_INTERVAL_MS) {
    stage1FailureBeepChangedMillis = now;
    stage1FailureBeepOn = !stage1FailureBeepOn;
  }

  // Enforce this warning after the regular Stage 1 buzzer logic has run.
  if (stage1FailureBeepOn) {
    ledcWrite(BUZZER_PIN, STAGE_1_BUZZER_LEVEL);
  } else {
    ledcWrite(BUZZER_PIN, 0);
  }
}



// ============================================================
//                 LITTLEFS CSV IMPLEMENTATION
// ============================================================

String rtcTimestamp() {
  DateTime now = rtc.now();
  char buffer[24];
  snprintf(buffer, sizeof(buffer), "%04d-%02d-%02d %02d:%02d:%02d",
           now.year(), now.month(), now.day(),
           now.hour(), now.minute(), now.second());
  return String(buffer);
}

String csvEscape(const String& value) {
  String out = value;
  out.replace("\"", "\"\"");
  if (out.indexOf(',') >= 0 || out.indexOf('"') >= 0 ||
      out.indexOf('\n') >= 0 || out.indexOf('\r') >= 0) {
    out = "\"" + out + "\"";
  }
  return out;
}

void initializeCsvFiles() {
  if (!LittleFS.begin(false)) {
    Serial.println("ERROR: LittleFS initialization failed; CSV logging disabled.");
    return;
  }

  if (!LittleFS.exists(SESSION_CSV_FILE)) {
    File f = LittleFS.open(SESSION_CSV_FILE, "w");
    if (f) {
      f.println("session_id,alarm_set_time,alarm_ring_start_time,alarm_off_time,stage1_start_time,stage1_end_time,pattern_success_count,pattern_failure_count,stage1_result,stage2_start_time,stage2_end_time,stage2_pass_count,stage2_fail_count,stage2_sensor_error_count,stage3_start_time,stage3_end_time,stage3_pass_count,stage3_fail_count,stage3_sensor_error_count,final_status,failure_stage,failure_reason");
      f.close();
    }
  }

  if (!LittleFS.exists(RADAR_CSV_FILE)) {
    File f = LittleFS.open(RADAR_CSV_FILE, "w");
    if (f) {
      f.println("session_id,stage_number,window_index,window_start_time,window_end_time,valid_sample_count,movement_sample_count,stationary_sample_count,moving_energy_avg,stationary_energy_avg,moving_energy_max,stationary_energy_max,window_result,sensor_error_count");
      f.close();
    }
  }

  pruneCsvFiles();
  Serial.println("LittleFS initialized; session.csv and radardata.csv ready.");
}

void pruneCsvFile(const char* path, const char* header) {
  if (!LittleFS.exists(path)) return;
  File input = LittleFS.open(path, "r");
  if (!input) return;

  String tempPath = String(path) + ".tmp";
  File output = LittleFS.open(tempPath, "w");
  if (!output) {
    input.close();
    return;
  }

  if (input.available()) input.readStringUntil('\n');
  output.println(header);

  DateTime now = rtc.now();
  uint32_t nowEpoch = now.unixtime();
  while (input.available()) {
    String row = input.readStringUntil('\n');
    row.trim();
    if (!row.length()) continue;

    int comma = row.indexOf(',');
    if (comma <= 0) continue;
    uint32_t rowEpoch = (uint32_t)strtoul(row.substring(0, comma).c_str(), nullptr, 10);

    // Rows with malformed/non-epoch IDs are retained rather than discarded.
    if (rowEpoch == 0 || nowEpoch < rowEpoch ||
        (nowEpoch - rowEpoch) <= CSV_RETENTION_SECONDS) {
      output.println(row);
    }
  }

  input.close();
  output.close();
  LittleFS.remove(path);
  LittleFS.rename(tempPath, path);
}

void pruneCsvFiles() {
  const char* sessionHeader = "session_id,alarm_set_time,alarm_ring_start_time,alarm_off_time,stage1_start_time,stage1_end_time,pattern_success_count,pattern_failure_count,stage1_result,stage2_start_time,stage2_end_time,stage2_pass_count,stage2_fail_count,stage2_sensor_error_count,stage3_start_time,stage3_end_time,stage3_pass_count,stage3_fail_count,stage3_sensor_error_count,final_status,failure_stage,failure_reason";
  const char* radarHeader = "session_id,stage_number,window_index,window_start_time,window_end_time,valid_sample_count,movement_sample_count,stationary_sample_count,moving_energy_avg,stationary_energy_avg,moving_energy_max,stationary_energy_max,window_result,sensor_error_count";
  pruneCsvFile(SESSION_CSV_FILE, sessionHeader);
  pruneCsvFile(RADAR_CSV_FILE, radarHeader);
}

void beginStoredSession(int alarmIndex) {
  DateTime now = rtc.now();
  activeSessionId = String((uint32_t)now.unixtime());
  if (alarmIndex >= 0 && alarmIndex < MAX_ALARMS) {
    char alarmTimeBuffer[24];
    snprintf(alarmTimeBuffer, sizeof(alarmTimeBuffer), "%04d-%02d-%02d %02d:%02d:00",
             now.year(), now.month(), now.day(),
             alarms[alarmIndex].hour, alarms[alarmIndex].minute);
    sessionAlarmSetTime = String(alarmTimeBuffer);
  } else {
    sessionAlarmSetTime = rtcTimestamp();
  }
  sessionAlarmRingStartTime = rtcTimestamp();
  sessionAlarmOffTime = "";
  sessionStage1StartTime = "";
  sessionStage1EndTime = "";
  sessionStage2StartTime = "";
  sessionStage2EndTime = "";
  sessionStage3StartTime = "";
  sessionStage3EndTime = "";
  sessionStage1Result = "NOT STARTED";
  sessionFinalStatus = "IN PROGRESS";
  sessionFailureStage = "";
  sessionFailureReason = "";
  sessionPatternSuccessCount = 0;
  sessionPatternFailureCount = 0;
  sessionStage2PassCount = 0;
  sessionStage2FailCount = 0;
  sessionStage2SensorErrorCount = 0;
  sessionStage3PassCount = 0;
  sessionStage3FailCount = 0;
  sessionStage3SensorErrorCount = 0;
  stage2WindowIndex = 0;
  stage3WindowIndex = 0;
  sessionRecordWritten = false;
  pruneCsvFiles();
  appendSessionCsvRow();
}

void appendSessionCsvRow() {
  if (activeSessionId.length() == 0) return;

  String row;
  String fields[] = {
    activeSessionId, sessionAlarmSetTime, sessionAlarmRingStartTime,
    sessionAlarmOffTime, sessionStage1StartTime, sessionStage1EndTime,
    String(sessionPatternSuccessCount), String(sessionPatternFailureCount),
    sessionStage1Result, sessionStage2StartTime, sessionStage2EndTime,
    String(sessionStage2PassCount), String(sessionStage2FailCount),
    String(sessionStage2SensorErrorCount), sessionStage3StartTime,
    sessionStage3EndTime, String(sessionStage3PassCount),
    String(sessionStage3FailCount), String(sessionStage3SensorErrorCount),
    sessionFinalStatus, sessionFailureStage, sessionFailureReason
  };

  for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); i++) {
    if (i) row += ',';
    row += csvEscape(fields[i]);
  }

  const char* header = "session_id,alarm_set_time,alarm_ring_start_time,alarm_off_time,stage1_start_time,stage1_end_time,pattern_success_count,pattern_failure_count,stage1_result,stage2_start_time,stage2_end_time,stage2_pass_count,stage2_fail_count,stage2_sensor_error_count,stage3_start_time,stage3_end_time,stage3_pass_count,stage3_fail_count,stage3_sensor_error_count,final_status,failure_stage,failure_reason";
  const char* tempPath = "/session.csv.tmp";

  File input = LittleFS.open(SESSION_CSV_FILE, "r");
  File output = LittleFS.open(tempPath, "w");
  if (!output) {
    if (input) input.close();
    Serial.println("ERROR: Cannot update session.csv");
    return;
  }

  bool replacedExisting = false;
  if (input) {
    bool firstLine = true;
    while (input.available()) {
      String existing = input.readStringUntil('\n');
      existing.trim();
      if (firstLine) {
        output.println(existing.length() ? existing : String(header));
        firstLine = false;
        continue;
      }
      if (!existing.length()) continue;

      int comma = existing.indexOf(',');
      String existingId = (comma >= 0) ? existing.substring(0, comma) : existing;
      if (existingId == activeSessionId) {
        if (!replacedExisting) {
          output.println(row);
          replacedExisting = true;
        }
      } else {
        output.println(existing);
      }
    }
    input.close();
  } else {
    output.println(header);
  }

  if (!replacedExisting) output.println(row);
  output.close();

  LittleFS.remove(SESSION_CSV_FILE);
  if (!LittleFS.rename(tempPath, SESSION_CSV_FILE)) {
    Serial.println("ERROR: Failed to replace session.csv");
    return;
  }
  sessionRecordWritten = true;
}

void finishStoredSession(const String& finalStatus,
                         const String& failureStage,
                         const String& failureReason) {
  if (activeSessionId.length() == 0) return;
  sessionFinalStatus = finalStatus;
  if (finalStatus == "SUCCESS") {
    sessionFailureStage = "";
    sessionFailureReason = "";
  }
  if (failureStage.length()) sessionFailureStage = failureStage;
  if (failureReason.length()) sessionFailureReason = failureReason;
  appendSessionCsvRow();
  activeSessionId = "";
}

void appendRadarCsvRow(uint8_t stageNumber, uint32_t windowIndex,
                       const String& windowStart, const String& windowEnd,
                       uint32_t validSamples, uint32_t movementSamples,
                       uint32_t stationarySamples,
                       float movingEnergyAvg, float stationaryEnergyAvg,
                       uint8_t movingEnergyMax, uint8_t stationaryEnergyMax,
                       const String& result, uint32_t sensorErrors) {
  if (activeSessionId.length() == 0) return;
  File f = LittleFS.open(RADAR_CSV_FILE, "a");
  if (!f) {
    Serial.println("ERROR: Cannot append radardata.csv");
    return;
  }

  f.print(activeSessionId); f.print(',');
  f.print(stageNumber); f.print(',');
  f.print(windowIndex); f.print(',');
  f.print(csvEscape(windowStart)); f.print(',');
  f.print(csvEscape(windowEnd)); f.print(',');
  f.print(validSamples); f.print(',');
  f.print(movementSamples); f.print(',');
  f.print(stationarySamples); f.print(',');
  f.print(movingEnergyAvg, 2); f.print(',');
  f.print(stationaryEnergyAvg, 2); f.print(',');
  f.print(movingEnergyMax); f.print(',');
  f.print(stationaryEnergyMax); f.print(',');
  f.print(csvEscape(result)); f.print(',');
  f.println(sensorErrors);
  f.close();
}

void handleDownloadSessionCsv() {
  if (!LittleFS.exists(SESSION_CSV_FILE)) {
    server.send(404, "text/plain", "session.csv not found");
    return;
  }
  File f = LittleFS.open(SESSION_CSV_FILE, "r");
  if (!f) {
    server.send(500, "text/plain", "Unable to open session.csv");
    return;
  }
  size_t expectedSize = f.size();
  server.sendHeader("Content-Disposition", "attachment; filename=session.csv");
  size_t sent = server.streamFile(f, "text/csv");
  f.close();

  if (sent == expectedSize) {
    LittleFS.remove(SESSION_CSV_FILE);
    File fresh = LittleFS.open(SESSION_CSV_FILE, "w");
    if (fresh) {
      fresh.println("session_id,alarm_set_time,alarm_ring_start_time,alarm_off_time,stage1_start_time,stage1_end_time,pattern_success_count,pattern_failure_count,stage1_result,stage2_start_time,stage2_end_time,stage2_pass_count,stage2_fail_count,stage2_sensor_error_count,stage3_start_time,stage3_end_time,stage3_pass_count,stage3_fail_count,stage3_sensor_error_count,final_status,failure_stage,failure_reason");
      fresh.close();
    }
  }
}

void handleDownloadRadarCsv() {
  if (!LittleFS.exists(RADAR_CSV_FILE)) {
    server.send(404, "text/plain", "radardata.csv not found");
    return;
  }
  File f = LittleFS.open(RADAR_CSV_FILE, "r");
  if (!f) {
    server.send(500, "text/plain", "Unable to open radardata.csv");
    return;
  }
  size_t expectedSize = f.size();
  server.sendHeader("Content-Disposition", "attachment; filename=radardata.csv");
  size_t sent = server.streamFile(f, "text/csv");
  f.close();

  if (sent == expectedSize) {
    LittleFS.remove(RADAR_CSV_FILE);
    File fresh = LittleFS.open(RADAR_CSV_FILE, "w");
    if (fresh) {
      fresh.println("session_id,stage_number,window_index,window_start_time,window_end_time,valid_sample_count,movement_sample_count,stationary_sample_count,moving_energy_avg,stationary_energy_avg,moving_energy_max,stationary_energy_max,window_result,sensor_error_count");
      fresh.close();
    }
  }
}

