#include <WiFi.h>
#include <WebServer.h>
#include <WiFiManager.h>
#include <ESPmDNS.h>
#include <FS.h>
#include <LittleFS.h>
#include <Ticker.h>
#include <Update.h>
#include <Homey.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include "time.h"
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_sntp.h>
#include <sys/time.h>

// --- Milestone 4+ Versie ---
#define FIRMWARE_VERSION "1.1.83"
#define MAX_REMOTES 20

// --- Pin Configuratie ---
#define RELAY_1 32
#define RELAY_2 33
#define RELAY_3 25
#define RELAY_4 26
#define SW_1 16
#define SW_2 17
#define SW_3 21
#define LED_PIN 23
#define BUTTON_PIN 0

// --- Timing / instellingen ---
#define RELAY_BREAK_MS       20     // Eerst uitschakelen, 20 ms wachten, dan inschakelen (break-before-make)
#define SWITCH_SAMPLE_MS     22     // Schakelaar-ingangen > 1 netperiode (20 ms) bemonsteren i.v.m. 50 Hz
#define SWITCH_POLL_MS       50     // Hoe vaak de muurschakelaar gelezen wordt
#define SWITCH_DEBOUNCE_MS   150    // Stand moet zo lang stabiel zijn voordat erop gereageerd wordt
#define WIFI_CHANGE_TIMEOUT  15000  // Na zoveel ms terug naar het vorige WiFi-netwerk
#define DEFAULT_TZ   "CET-1CEST,M3.5.0,M10.5.0/3"   // Nederland, inclusief zomer/wintertijd
#define DEFAULT_NTP1 "nl.pool.ntp.org"
#define DEFAULT_NTP2 "time.cloudflare.com"

// --- Variabelen ---
int currentSpeed = 0;
int lastPhysicalSpeed = -1;
unsigned long lastPhysicalChangeMillis = 0;
unsigned long overrideStartMillis = 0;
unsigned long overrideDurationMs = 0;
int manual_override_minutes = 0;
bool homey_enabled = false;
bool homey_initialized = false;
volatile bool emergency_lock = false;
volatile bool homey_update_req = false;
volatile bool mqtt_publish_req = false;
volatile bool mqtt_is_connected = false;

// Relais-status (bijgehouden in software voor break-before-make)
bool relayState[3] = {false, false, false};
const uint8_t relayPins[3] = {RELAY_1, RELAY_2, RELAY_3};

// AB Variabelen (20 stuks)
String pairedRemotes[MAX_REMOTES];
String remoteNames[MAX_REMOTES];
String lastRemoteAction = "Geen";
bool pairingMode = false;
bool justPairedFlag = false;
unsigned long pairingTimeout = 0;

unsigned long buttonPressStart = 0;
bool isButtonPressed = false;
int LxPermanent = 0;
// Bij een verkeerd bedrade muurschakelaar: stand 2 en 3 van de muurschakelaar omwisselen (Midden <-> Hoog).
bool swap_mid_high = false;
volatile uint8_t lastSwitchMask = 0;
volatile int lastSwitchPos = 0;

// MQTT
bool mqtt_enabled = false;
char mqtt_server[40] = "";
int mqtt_port = 1883;
char mqtt_user[40] = "";
char mqtt_pass[40] = "";
char mqtt_state_topic[64] = "ventilatie/state";
char mqtt_command_topic[64] = "ventilatie/command";
char last_change_time[30] = "Nooit";
unsigned long lastMqttAttempt = 0;

// Home Assistant MQTT discovery
#define HA_PREFIX "homeassistant"
bool ha_discovery = true;                  // Aan: SmartSwitch meldt zich automatisch aan bij Home Assistant
volatile bool ha_discovery_req = false;    // Gezet bij (her)verbinden of als Home Assistant opnieuw start
char dev_uid[13] = "";                     // MAC-adres zonder dubbele punten, uniek per apparaat
char mqtt_avail_topic[48] = "";            // "online"/"offline" (offline via MQTT Last Will)
int lastOnSpeed = 1;                       // Stand bij "aan" vanuit Home Assistant
struct HaEntity { const char* component; const char* object; };
const HaEntity HA_ENTITIES[] = {
  {"fan", "fan"}, {"select", "stand"}, {"switch", "schedule"},
  {"binary_sensor", "lock"}, {"sensor", "override"}, {"sensor", "last_change"}
};

// WiFi
bool wifi_change_pending = false;
bool wifi_change_trying = false;
unsigned long wifi_change_start = 0;
bool should_restart = false;
String pending_ssid = "";
String pending_pass = "";
String previous_ssid = "";
String previous_pass = "";
bool portalActive = false;
bool webServerStarted = false;

char custom_hostname[40];
bool mdnsStarted = false;
unsigned long lastWifiRetry = 0;
float currentLedInterval = 0;
Ticker ledTicker;
WebServer server(80);
WiFiManager wm;
WiFiClient espClient;
PubSubClient mqttClient(espClient);

// Tijd: door de gebruiker in te stellen (Instellingen > Tijd)
char ntp_server1[64] = DEFAULT_NTP1;
char ntp_server2[64] = DEFAULT_NTP2;
char tz_info[64] = DEFAULT_TZ;
char tz_name[40] = "Europe/Amsterdam";   // Gekozen land/regio (of "custom")

struct TzEntry { const char* key; const char* label; const char* posix; };
const TzEntry TZ_TABLE[] = {
  {"Europe/Tirane",      "Albani&euml;",               "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Andorra",     "Andorra",                    "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Asia/Yerevan",       "Armeni&euml;",               "<+04>-4"},
  {"Asia/Baku",          "Azerbeidzjan",               "<+04>-4"},
  {"Atlantic/Azores",    "Azoren (Portugal)",          "<-01>1<+00>,M3.5.0/0,M10.5.0/1"},
  {"Europe/Brussels",    "Belgi&euml;",                "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Sarajevo",    "Bosni&euml; en Herzegovina", "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Sofia",       "Bulgarije",                  "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Atlantic/Canary",    "Canarische Eilanden (Spanje)","WET0WEST,M3.5.0/1,M10.5.0"},
  {"Asia/Nicosia",       "Cyprus",                     "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Copenhagen",  "Denemarken",                 "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Berlin",      "Duitsland",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Tallinn",     "Estland",                    "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Atlantic/Faroe",     "Fa&euml;r&ouml;er",          "WET0WEST,M3.5.0/1,M10.5.0"},
  {"Europe/Helsinki",    "Finland",                    "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Paris",       "Frankrijk",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Asia/Tbilisi",       "Georgi&euml;",               "<+04>-4"},
  {"Europe/Gibraltar",   "Gibraltar",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Athens",      "Griekenland",                "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Budapest",    "Hongarije",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Dublin",      "Ierland",                    "IST-1GMT0,M10.5.0,M3.5.0/1"},
  {"Atlantic/Reykjavik", "IJsland",                    "GMT0"},
  {"Europe/Rome",        "Itali&euml;",                "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Pristina",    "Kosovo",                     "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Zagreb",      "Kroati&euml;",               "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Riga",        "Letland",                    "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Vaduz",       "Liechtenstein",              "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Vilnius",     "Litouwen",                   "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Luxembourg",  "Luxemburg",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Atlantic/Madeira",   "Madeira (Portugal)",         "WET0WEST,M3.5.0/1,M10.5.0"},
  {"Europe/Malta",       "Malta",                      "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Chisinau",    "Moldavi&euml;",              "EET-2EEST,M3.5.0,M10.5.0/3"},
  {"Europe/Monaco",      "Monaco",                     "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Podgorica",   "Montenegro",                 "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Amsterdam",   "Nederland",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Skopje",      "Noord-Macedoni&euml;",       "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Oslo",        "Noorwegen",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Kyiv",        "Oekra&iuml;ne",              "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Vienna",      "Oostenrijk",                 "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Warsaw",      "Polen",                      "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Lisbon",      "Portugal",                   "WET0WEST,M3.5.0/1,M10.5.0"},
  {"Europe/Bucharest",   "Roemeni&euml;",              "EET-2EEST,M3.5.0/3,M10.5.0/4"},
  {"Europe/Kaliningrad", "Rusland - Kaliningrad",      "EET-2"},
  {"Europe/Moscow",      "Rusland - Moskou",           "MSK-3"},
  {"Europe/San_Marino",  "San Marino",                 "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Belgrade",    "Servi&euml;",                "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Ljubljana",   "Sloveni&euml;",              "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Bratislava",  "Slowakije",                  "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Madrid",      "Spanje",                     "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Prague",      "Tsjechi&euml;",              "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Istanbul",    "Turkije",                    "<+03>-3"},
  {"Europe/Vatican",     "Vaticaanstad",               "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/London",      "Verenigd Koninkrijk",        "GMT0BST,M3.5.0/1,M10.5.0"},
  {"Europe/Minsk",       "Wit-Rusland",                "<+03>-3"},
  {"Europe/Stockholm",   "Zweden",                     "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Europe/Zurich",      "Zwitserland",                "CET-1CEST,M3.5.0,M10.5.0/3"},
  {"Etc/UTC",            "UTC (geen zomertijd)",       "UTC0"}
};
const int TZ_COUNT = sizeof(TZ_TABLE) / sizeof(TZ_TABLE[0]);
unsigned long lastNtpSyncMillis = 0;

SemaphoreHandle_t speedMutex = NULL;
QueueHandle_t espNowQueue = NULL;

typedef struct struct_message { char msgType[10]; int speed; } struct_message;
typedef struct { uint8_t mac[6]; char msgType[10]; int speed; } EspNowEvent;

// --- Weekprogramma ---
// 7 dagen (0 = maandag) x max. 8 schakelmomenten. Een stand geldt tot het volgende schakelmoment.
// Handmatige bediening (schakelaar, AB, web, Homey, MQTT, HTTP) geldt ook tot het volgende schakelmoment.
#define SCHED_MAX 8
struct SchedPoint { int16_t minute; int8_t speed; };
SchedPoint sched[7][SCHED_MAX];
uint8_t schedCount[7] = {0, 0, 0, 0, 0, 0, 0};
volatile bool schedule_enabled = false;
volatile bool scheduleSaveReq = false;     // Gezet vanuit MQTT-taak, verwerkt in loop()
long lastScheduleKey = -1;                 // -1 = huidige schakelmoment (opnieuw) toepassen
volatile bool ntpSynced = false;
const char* DAY_SHORT[7] = {"ma", "di", "wo", "do", "vr", "za", "zo"};
const char* SPEED_NAME[4] = {"UIT", "Laag", "Midden", "Hoog"};

// --- Forward Declarations ---
String getSignalFullStatus();
void setVentilationSpeed(int speed, String source);
void publishMQTTStatus();
void doPublishMQTT();
void publishHADiscovery();
void mqttCallback(char* topic, byte* payload, unsigned int length);
void onDimChange();
void backgroundTask(void * pvParameters);
long getOverrideRemainingSeconds();
void loadSettings();
void saveSettings();
void updateTimestamp();
void OnDataRecv(const esp_now_recv_info_t *recv_info, const uint8_t *incomingData, int len);

// --- Hulpfuncties: tekst veilig maken voor HTML en JSON ---
String htmlEscape(const String& s) {
  String o; o.reserve(s.length() + 8);
  for (unsigned int i = 0; i < s.length(); i++) {
    char c = s[i];
    switch (c) {
      case '&':  o += "&amp;";  break;
      case '<':  o += "&lt;";   break;
      case '>':  o += "&gt;";   break;
      case '"':  o += "&quot;"; break;
      case '\'': o += "&#39;";  break;
      default:   o += c;
    }
  }
  return o;
}

String jsonEscape(const String& s) {
  String o; o.reserve(s.length() + 8);
  for (unsigned int i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '"' || c == '\\') { o += '\\'; o += c; }
    else if ((uint8_t)c < 0x20) { o += ' '; }
    else o += c;
  }
  return o;
}

// --- LED Functies ---
void flipLed() { digitalWrite(LED_PIN, !digitalRead(LED_PIN)); }
void setLedMode(float interval) {
  if (currentLedInterval == interval) return;
  currentLedInterval = interval;
  ledTicker.detach();
  if (interval < 0) digitalWrite(LED_PIN, HIGH);
  else if (interval == 0) digitalWrite(LED_PIN, LOW);
  else ledTicker.attach(interval, flipLed);
}

// --- Manual Override (bestand tegen millis()-overloop na 49 dagen) ---
void startOverride() {
  overrideStartMillis = millis();
  overrideDurationMs = (unsigned long)manual_override_minutes * 60000UL;
}
void clearOverride() { overrideDurationMs = 0; }

long getOverrideRemainingSeconds() {
  unsigned long dur = overrideDurationMs;
  if (dur == 0) return 0;
  unsigned long elapsed = millis() - overrideStartMillis;
  if (elapsed >= dur) { overrideDurationMs = 0; return 0; }
  return (long)((dur - elapsed) / 1000);
}

unsigned long getSecondsSinceLastPhysicalChange() {
  return (millis() - lastPhysicalChangeMillis) / 1000;
}

// --- Relais: break-before-make ---
// Relais die uit moeten gaan eerst uit, kort wachten, dan pas de nieuwe aan.
// Een relais dat aan blijft (de permanente fase) wordt niet aangeraakt.
void applyRelays(bool t1, bool t2, bool t3) {
  bool target[3] = {t1, t2, t3};
  bool anyOff = false, anyOn = false;
  for (int i = 0; i < 3; i++) {
    if (relayState[i] && !target[i]) { digitalWrite(relayPins[i], LOW); relayState[i] = false; anyOff = true; }
  }
  for (int i = 0; i < 3; i++) { if (!relayState[i] && target[i]) anyOn = true; }
  if (anyOff && anyOn) delay(RELAY_BREAK_MS);
  for (int i = 0; i < 3; i++) {
    if (!relayState[i] && target[i]) { digitalWrite(relayPins[i], HIGH); relayState[i] = true; }
  }
}

void forceRelaysOff() {
  for (int i = 0; i < 3; i++) { digitalWrite(relayPins[i], LOW); relayState[i] = false; }
  digitalWrite(RELAY_4, LOW);
}

// --- Muurschakelaar lezen ---
// Bemonstert ruim één netperiode: een ingang telt als actief als hij in dat venster LOW is geweest.
// Werkt zowel met afgevlakte als met pulserende (50 Hz) optocoupler-uitgangen.
uint8_t readSwitchMask() {
  uint8_t m = 0;
  unsigned long t0 = millis();
  do {
    if (digitalRead(SW_1) == LOW) m |= 0x01;
    if (digitalRead(SW_2) == LOW) m |= 0x02;
    if (digitalRead(SW_3) == LOW) m |= 0x04;
    delayMicroseconds(500);
  } while (millis() - t0 < SWITCH_SAMPLE_MS);
  return m;
}

// Ventilatorstand bij een gelezen schakelaarstand (0 = schakelaar op 0 -> Laag ter bescherming)
int mapSwitchSpeed(int cp) {
  if (cp == 2) return swap_mid_high ? 3 : 2;
  if (cp == 3) return swap_mid_high ? 2 : 3;
  if (cp == 1) return 1;
  return 1;
}

// Bijvoorbeeld "L1 + L3", of "geen"
String maskToPhases(uint8_t m) {
  String s = "";
  if (m & 0x01) s += "L1";
  if (m & 0x02) { if (s.length()) s += " + "; s += "L2"; }
  if (m & 0x04) { if (s.length()) s += " + "; s += "L3"; }
  return s.length() ? s : String("geen");
}

int logicalFromMask(uint8_t m) {
  bool sw1 = m & 0x01; bool sw2 = m & 0x02; bool sw3 = m & 0x04;
  if (sw1 && sw2 && sw3) return 99;
  if (LxPermanent == 3) { if (sw1) return 3; if (sw2) return 2; if (sw3) return 1; }
  else { if (sw3) return 3; if (sw2) return 2; if (sw1) return 1; }
  return 0;
}

// Automatische detectie permanente fase (zoals in de handleiding):
// alleen L1 actief -> L1-box, alleen L3 actief -> L3-box. Muurschakelaar moet op stand 1 staan.
bool autoDetectPermanentPhase(uint8_t m) {
  if (LxPermanent != 0) return false;
  if (m == 0x01) LxPermanent = 1;
  else if (m == 0x04) LxPermanent = 3;
  else return false;
  saveSettings();
  Serial.printf("Permanente fase automatisch gedetecteerd: L%d\n", LxPermanent);
  return true;
}

// --- Noodvergrendeling ---
void triggerEmergencyLock() {
  if (speedMutex) xSemaphoreTake(speedMutex, portMAX_DELAY);
  emergency_lock = true;
  forceRelaysOff();
  currentSpeed = 0;
  if (speedMutex) xSemaphoreGive(speedMutex);
  ledTicker.detach(); currentLedInterval = -2;
  Serial.println("EMERGENCY LOCK: spanning op L1, L2 en L3 tegelijk!");
  updateTimestamp(); homey_update_req = true; publishMQTTStatus();
}

// --- Background Task (Core 1) ---
void backgroundTask(void * pvParameters) {
  for(;;) {
    if (WiFi.status() == WL_CONNECTED && !wifi_change_trying && !portalActive) {
      if (homey_enabled && !homey_initialized) {
          vTaskDelay(5000 / portTICK_PERIOD_MS);
          Homey.begin(custom_hostname);
          Homey.clear();
          Homey.addCapability("dim", onDimChange);
          homey_initialized = true;
      }
      if (homey_initialized) {
        Homey.loop();
        if (homey_update_req) {
          Homey.setCapabilityValue("dim", (float)(currentSpeed / 3.0));
          homey_update_req = false;
        }
      }
      if (mqtt_enabled && strlen(mqtt_server) > 0) {
        if (!mqttClient.connected()) {
          mqtt_is_connected = false;
          if (millis() - lastMqttAttempt > 15000) {
            lastMqttAttempt = millis();
            if (dev_uid[0] == '\0') {
              String mac = WiFi.macAddress(); mac.replace(":", ""); mac.toLowerCase();
              strncpy(dev_uid, mac.c_str(), 12); dev_uid[12] = '\0';
              snprintf(mqtt_avail_topic, sizeof(mqtt_avail_topic), "smartswitch/%s/status", dev_uid);
            }
            // Last Will: de broker meldt "offline" als de verbinding wegvalt.
            if (mqttClient.connect(("VentBox-" + String(WiFi.macAddress())).c_str(), mqtt_user, mqtt_pass,
                                   mqtt_avail_topic, 0, true, "offline")) {
              mqttClient.publish(mqtt_avail_topic, "online", true);
              mqttClient.subscribe(mqtt_command_topic);
              mqttClient.subscribe(HA_PREFIX "/status");   // Home Assistant herstart -> discovery opnieuw sturen
              ha_discovery_req = true;
              mqtt_publish_req = true;
            }
          }
        } else {
          mqtt_is_connected = true;
          mqttClient.loop();
          // Status ook publiceren als de override afloopt, en elke minuut (resterende tijd in Home Assistant).
          static unsigned long lastPeriodicPublish = 0;
          static bool lastOverrideActive = false;
          bool overrideActive = getOverrideRemainingSeconds() > 0;
          if (overrideActive != lastOverrideActive || millis() - lastPeriodicPublish > 60000) {
            lastOverrideActive = overrideActive; lastPeriodicPublish = millis(); mqtt_publish_req = true;
          }
          // Alleen deze taak gebruikt mqttClient; andere taken zetten alleen een vlag.
          if (ha_discovery_req) { ha_discovery_req = false; publishHADiscovery(); }
          if (mqtt_publish_req) { mqtt_publish_req = false; doPublishMQTT(); }
        }
      }
    } else {
      mqtt_is_connected = false;
    }
    vTaskDelay(10 / portTICK_PERIOD_MS);
  }
}

void loadSettings() {
  for(int i=0; i<MAX_REMOTES; i++) { pairedRemotes[i] = ""; remoteNames[i] = "AB " + String(i+1); }
  if (LittleFS.exists("/config.txt")) {
    File file = LittleFS.open("/config.txt", "r");
    String h = file.readStringUntil('\n'); h.trim();
    String m = file.readStringUntil('\n'); m.trim();
    String hy = file.readStringUntil('\n'); hy.trim();
    String me = file.readStringUntil('\n'); me.trim();
    String ms = file.readStringUntil('\n'); ms.trim();
    String mp = file.readStringUntil('\n'); mp.trim();
    String mu = file.readStringUntil('\n'); mu.trim();
    String mw = file.readStringUntil('\n'); mw.trim();
    String mst = file.readStringUntil('\n'); mst.trim();
    String mct = file.readStringUntil('\n'); mct.trim();
    String lxp = file.readStringUntil('\n'); lxp.trim();
    String n1 = file.readStringUntil('\n'); n1.trim();
    String n2 = file.readStringUntil('\n'); n2.trim();
    String tz = file.readStringUntil('\n'); tz.trim();
    if (n1.length() > 0) n1.toCharArray(ntp_server1, 64);
    if (n2.length() > 0) n2.toCharArray(ntp_server2, 64);
    if (tz.length() > 0) tz.toCharArray(tz_info, 64);
    String tzn = file.readStringUntil('\n'); tzn.trim();
    if (tzn.length() > 0) tzn.toCharArray(tz_name, 40);
    else {   // Oude config zonder land: eerste land met dezelfde tijdzone kiezen
      bool found = false;
      for (int i = 0; i < TZ_COUNT; i++) { if (strcmp(TZ_TABLE[i].posix, tz_info) == 0) { strncpy(tz_name, TZ_TABLE[i].key, 39); tz_name[39] = '\0'; found = true; break; } }
      if (!found) strcpy(tz_name, "custom");
    }
    String sw = file.readStringUntil('\n'); sw.trim();
    swap_mid_high = (sw == "1" || sw == "132");   // "132" = instelling uit firmware 1.1.80
    String hd = file.readStringUntil('\n'); hd.trim();
    if (hd.length() > 0) ha_discovery = (hd == "1");   // Ontbreekt in oudere config: standaard aan
    if (h.length() > 0) h.toCharArray(custom_hostname, 40);
    if (m.length() > 0) manual_override_minutes = m.toInt();
    if (hy.length() > 0) homey_enabled = (hy == "1");
    if (me.length() > 0) mqtt_enabled = (me == "1");
    if (ms.length() > 0) ms.toCharArray(mqtt_server, 40);
    if (mp.length() > 0) mqtt_port = mp.toInt();
    if (mu.length() > 0) mu.toCharArray(mqtt_user, 40);
    if (mw.length() > 0) mw.toCharArray(mqtt_pass, 40);
    if (mst.length() > 0) mst.toCharArray(mqtt_state_topic, 64);
    if (mct.length() > 0) mct.toCharArray(mqtt_command_topic, 64);
    if (lxp.length() > 0) LxPermanent = lxp.toInt();
    file.close();
  } else { strcpy(custom_hostname, "ventilatiebox"); LxPermanent = 0; }

  if (LittleFS.exists("/remotes.txt")) {
    File file = LittleFS.open("/remotes.txt", "r");
    for(int i=0; i<MAX_REMOTES; i++) { if (file.available()) { pairedRemotes[i] = file.readStringUntil('\n'); pairedRemotes[i].trim(); } }
    file.close();
  }
  if (LittleFS.exists("/remotenames.txt")) {
    File file = LittleFS.open("/remotenames.txt", "r");
    for(int i=0; i<MAX_REMOTES; i++) { if (file.available()) { String n = file.readStringUntil('\n'); n.trim(); if(n.length() > 0) remoteNames[i] = n; } }
    file.close();
  }
}

void saveSettings() {
  File file = LittleFS.open("/config.txt", "w");
  file.println(custom_hostname); file.println(manual_override_minutes);
  file.println(homey_enabled ? "1" : "0"); file.println(mqtt_enabled ? "1" : "0");
  file.println(mqtt_server); file.println(mqtt_port);
  file.println(mqtt_user); file.println(mqtt_pass);
  file.println(mqtt_state_topic); file.println(mqtt_command_topic);
  file.println(LxPermanent);
  file.println(ntp_server1); file.println(ntp_server2); file.println(tz_info); file.println(tz_name);
  file.println(swap_mid_high ? "1" : "0");
  file.println(ha_discovery ? "1" : "0");
  file.close();
  File f2 = LittleFS.open("/remotes.txt", "w");
  for(int i=0; i<MAX_REMOTES; i++) { if (pairedRemotes[i].length() > 0) f2.println(pairedRemotes[i]); }
  f2.close();
  File f3 = LittleFS.open("/remotenames.txt", "w");
  for(int i=0; i<MAX_REMOTES; i++) { if (pairedRemotes[i].length() > 0) f3.println(remoteNames[i]); }
  f3.close();
}

// --- ESP-NOW ---
String macToString(const uint8_t* mac) {
  char macStr[18];
  snprintf(macStr, sizeof(macStr), "%02X:%02X:%02X:%02X:%02X:%02X", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  return String(macStr);
}

bool macFromString(const String& s, uint8_t* out) {
  return sscanf(s.c_str(), "%hhx:%hhx:%hhx:%hhx:%hhx:%hhx", &out[0], &out[1], &out[2], &out[3], &out[4], &out[5]) == 6;
}

int findRemote(const String& mac) {
  for (int i = 0; i < MAX_REMOTES; i++) { if (pairedRemotes[i].length() > 0 && pairedRemotes[i] == mac) return i; }
  return -1;
}

void ensurePeer(const uint8_t* mac) {
  if (!esp_now_is_peer_exist(mac)) {
    esp_now_peer_info_t pi = {};
    memcpy(pi.peer_addr, mac, 6);
    esp_now_add_peer(&pi);
  }
}

void sendEspNow(const uint8_t* mac, const char* type) {
  struct_message reply = {};
  strncpy(reply.msgType, type, sizeof(reply.msgType) - 1);
  reply.speed = currentSpeed;
  ensurePeer(mac);
  esp_now_send(mac, (uint8_t *) &reply, sizeof(reply));
}

// Callback draait in de WiFi-taak: hier alleen controleren en in een wachtrij zetten.
// De verwerking gebeurt in loop() (geen bestandstoegang/blokkeren in de WiFi-taak).
void OnDataRecv(const esp_now_recv_info_t *recv_info, const uint8_t *incomingData, int len) {
  if (espNowQueue == NULL || recv_info == NULL || incomingData == NULL) return;
  if (len < (int)sizeof(struct_message)) return;   // Te kort pakket negeren
  struct_message msg;
  memcpy(&msg, incomingData, sizeof(msg));
  msg.msgType[sizeof(msg.msgType) - 1] = '\0';     // Altijd afgesloten string
  EspNowEvent ev;
  memcpy(ev.mac, recv_info->src_addr, 6);
  memcpy(ev.msgType, msg.msgType, sizeof(ev.msgType));
  ev.speed = msg.speed;
  xQueueSend(espNowQueue, &ev, 0);
}

void processEspNowEvents() {
  EspNowEvent ev;
  while (espNowQueue && xQueueReceive(espNowQueue, &ev, 0) == pdTRUE) {
    String macStr = macToString(ev.mac);
    int idx = findRemote(macStr);

    if (strcmp(ev.msgType, "PAIR") == 0) {
      if (!pairingMode) continue;
      int slot = idx;
      if (slot < 0) { for (int i = 0; i < MAX_REMOTES; i++) { if (pairedRemotes[i].length() == 0) { slot = i; break; } } }
      if (slot < 0) { Serial.println("Koppelen mislukt: maximaal aantal AB's bereikt."); continue; }
      pairedRemotes[slot] = macStr;
      saveSettings();
      pairingMode = false; justPairedFlag = true;
      sendEspNow(ev.mac, "CONFIRM");
    }
    else if (strcmp(ev.msgType, "PING") == 0) {
      // Alleen gekoppelde AB's krijgen antwoord; een niet-gekoppelde AB knippert dan (zoals in de handleiding).
      if (idx >= 0) sendEspNow(ev.mac, "PONG");
    }
    else if (strcmp(ev.msgType, "CMD") == 0) {
      if (idx < 0) continue;
      if (ev.speed < 0 || ev.speed > 3) continue;
      if (emergency_lock) continue;            // Geen ACK: AB laat zien dat het commando niet is uitgevoerd
      String btnName = (ev.speed == 0) ? "UIT" : (ev.speed == 1) ? "LAAG" : (ev.speed == 2) ? "MIDDEN" : "HOOG";
      lastRemoteAction = remoteNames[idx] + " (" + btnName + ")";
      startOverride();
      lastPhysicalChangeMillis = millis();
      setVentilationSpeed(ev.speed, "remote");
      sendEspNow(ev.mac, "ACK");
    }
  }
}

void sendRedirect(String msg, int delayMs = 3000) {
  String html = "<!DOCTYPE html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><style>html{font-family:Arial;text-align:center;background:#f4f4f9;color:#333;padding-top:50px;} .c{max-width:400px;margin:auto;background:white;padding:30px;border-radius:15px;box-shadow:0 4px 6px rgba(0,0,0,0.1);} .loader{border:4px solid #f3f3f3;border-top:4px solid #3498db;border-radius:50%;width:30px;height:30px;animation:spin 1s linear infinite;margin:20px auto;} @keyframes spin{0%{transform:rotate(0deg);}100%{transform:rotate(360deg);}}</style><script>setTimeout(function(){location.href='/';}," + String(delayMs) + ");</script></head><body><div class='c'><h2>" + msg + "</h2><div class='loader'></div><p>Terug naar home...</p></div></body></html>";
  server.send(200, "text/html; charset=utf-8", html);
}

String getSignalFullStatus() {
  if (WiFi.status() != WL_CONNECTED) return "Niet verbonden";
  long rssi = WiFi.RSSI();
  int quality = (rssi <= -100) ? 0 : (rssi >= -50) ? 100 : 2 * (rssi + 100);
  return String(quality) + "% (" + String(rssi) + " dBm)";
}

void updateTimestamp() {
  // Timeout 0: niet blokkeren als de tijd (nog) niet bekend is, bv. zonder internet.
  struct tm ti; if(!getLocalTime(&ti, 0)){ strcpy(last_change_time, "Tijd onbekend"); return; }
  strftime(last_change_time, 30, "%Y-%m-%d %H:%M:%S", &ti);
}

// ==================== WEEKPROGRAMMA ====================
bool timeValid() { return time(nullptr) > 1700000000; }
// Bijvoorbeeld "wo 18-11-2026 10:24:05", of "Onbekend"
String timeText() {
  if (!timeValid()) return "Onbekend";
  time_t now = time(nullptr); struct tm t; localtime_r(&now, &t);
  char b[24]; strftime(b, sizeof(b), "%d-%m-%Y %H:%M:%S", &t);
  return String(DAY_SHORT[(t.tm_wday + 6) % 7]) + " " + String(b);
}
void ntpSyncCallback(struct timeval *tv) { ntpSynced = true; lastNtpSyncMillis = millis(); }

void sortScheduleDay(SchedPoint* p, uint8_t n) {
  for (int i = 1; i < n; i++) {
    SchedPoint k = p[i]; int j = i - 1;
    while (j >= 0 && p[j].minute > k.minute) { p[j + 1] = p[j]; j--; }
    p[j + 1] = k;
  }
}

String scheduleDaysJson() {
  String s = "[";
  for (int d = 0; d < 7; d++) {
    if (d) s += ",";
    s += "[";
    for (int i = 0; i < schedCount[d]; i++) {
      if (i) s += ",";
      s += "[" + String(sched[d][i].minute) + "," + String(sched[d][i].speed) + "]";
    }
    s += "]";
  }
  return s + "]";
}

void saveSchedule() {
  File f = LittleFS.open("/schedule.json", "w");
  if (!f) return;
  f.print("{\"en\":"); f.print(schedule_enabled ? "true" : "false");
  f.print(",\"d\":"); f.print(scheduleDaysJson()); f.print("}");
  f.close();
}

// Controleert en neemt een schema over uit JSON: {"en":true,"d":[[[minuut,stand],...] x 7]}
bool parseScheduleDoc(JsonDocument& doc) {
  JsonArray days = doc["d"].as<JsonArray>();
  if (days.isNull() || days.size() != 7) return false;
  SchedPoint tmp[7][SCHED_MAX];
  uint8_t cnt[7] = {0, 0, 0, 0, 0, 0, 0};
  for (int d = 0; d < 7; d++) {
    JsonArray pts = days[d].as<JsonArray>();
    if (pts.isNull()) return false;
    for (JsonVariant p : pts) {
      if (cnt[d] >= SCHED_MAX) return false;
      JsonArray pa = p.as<JsonArray>();
      if (pa.isNull() || pa.size() != 2) return false;
      int m = pa[0] | -1; int s = pa[1] | -1;
      if (m < 0 || m > 1439 || s < 0 || s > 3) return false;
      tmp[d][cnt[d]].minute = (int16_t)m; tmp[d][cnt[d]].speed = (int8_t)s; cnt[d]++;
    }
    sortScheduleDay(tmp[d], cnt[d]);
  }
  for (int d = 0; d < 7; d++) { schedCount[d] = cnt[d]; for (int i = 0; i < cnt[d]; i++) sched[d][i] = tmp[d][i]; }
  if (!doc["en"].isNull()) schedule_enabled = doc["en"].as<bool>();
  return true;
}

void loadSchedule() {
  if (!LittleFS.exists("/schedule.json")) return;
  File f = LittleFS.open("/schedule.json", "r");
  if (!f) return;
  String body = f.readString(); f.close();
  DynamicJsonDocument doc(4096);
  if (deserializeJson(doc, body) == DeserializationError::Ok) parseScheduleDoc(doc);
}

// Zoekt het schakelmoment dat nu geldt (vandaag of een eerdere dag).
// key is uniek per schakelmoment in de tijd, zodat elk moment precies één keer wordt toegepast.
bool findActivePoint(time_t now, int &speed, long &key) {
  for (int k = 0; k < 8; k++) {
    time_t tk = now - (time_t)k * 86400;
    struct tm t; localtime_r(&tk, &t);
    int d = (t.tm_wday + 6) % 7;
    int limit = (k == 0) ? (t.tm_hour * 60 + t.tm_min) : 1439;
    for (int i = schedCount[d] - 1; i >= 0; i--) {
      if (sched[d][i].minute <= limit) {
        speed = sched[d][i].speed;
        key = ((long)t.tm_year * 400L + t.tm_yday) * 1440L + sched[d][i].minute;
        return true;
      }
    }
  }
  return false;
}

String scheduleNextText() {
  if (!timeValid()) return "";
  time_t now = time(nullptr);
  for (int k = 0; k < 8; k++) {
    time_t tk = now + (time_t)k * 86400;
    struct tm t; localtime_r(&tk, &t);
    int d = (t.tm_wday + 6) % 7;
    int cur = t.tm_hour * 60 + t.tm_min;
    for (int i = 0; i < schedCount[d]; i++) {
      if (k == 0 && sched[d][i].minute <= cur) continue;
      char buf[32];
      snprintf(buf, sizeof(buf), "%s %02d:%02d %s", k == 0 ? "vandaag" : (k == 1 ? "morgen" : DAY_SHORT[d]),
               sched[d][i].minute / 60, sched[d][i].minute % 60, SPEED_NAME[sched[d][i].speed]);
      return String(buf);
    }
  }
  return "";
}

String scheduleApiJson() {
  int wday = 0, mins = 0;
  bool tv = timeValid();
  if (tv) { time_t now = time(nullptr); struct tm t; localtime_r(&now, &t); wday = (t.tm_wday + 6) % 7; mins = t.tm_hour * 60 + t.tm_min; }
  return "{\"en\":" + String(schedule_enabled ? "true" : "false") +
         ",\"time_ok\":" + String(tv ? "true" : "false") +
         ",\"ntp\":" + String(ntpSynced ? "true" : "false") +
         ",\"wday\":" + String(wday) + ",\"min\":" + String(mins) +
         ",\"time\":\"" + timeText() + "\"" +
         ",\"next\":\"" + jsonEscape(schedule_enabled ? scheduleNextText() : String("")) + "\"" +
         ",\"d\":" + scheduleDaysJson() + "}";
}

void setVentilationSpeed(int speed, String source);
void scheduleTick() {
  static unsigned long lastCheck = 0;
  if (millis() - lastCheck < 1000) return;
  lastCheck = millis();
  if (scheduleSaveReq) { scheduleSaveReq = false; saveSchedule(); lastScheduleKey = -1; }
  if (!schedule_enabled || emergency_lock || !timeValid()) return;
  int speed; long key;
  if (!findActivePoint(time(nullptr), speed, key)) return;
  if (key == lastScheduleKey) return;
  lastScheduleKey = key;
  clearOverride();                       // Nieuw schakelmoment: handmatige keuze vervalt
  setVentilationSpeed(speed, "schedule");
  publishMQTTStatus();
  Serial.printf("Weekprogramma: stand %d\n", speed);
}
// ==================== EINDE WEEKPROGRAMMA ====================

void setVentilationSpeed(int speed, String source) {
  if (emergency_lock) return;
  if (speed < 0 || speed > 3) return;
  if (speedMutex) xSemaphoreTake(speedMutex, portMAX_DELAY);
  if (emergency_lock || (speed == currentSpeed && source != "initial")) {
    if (speedMutex) xSemaphoreGive(speedMutex);
    return;
  }
  bool r1 = false, r2 = false, r3 = false;
  if (speed > 0) {
    if (LxPermanent == 3) { r3 = true; if (speed == 2) r2 = true; if (speed == 3) r1 = true; }
    else { r1 = true; if (speed == 2) r2 = true; if (speed == 3) r3 = true; }
  }
  applyRelays(r1, r2, r3);
  currentSpeed = speed;
  if (speed > 0) lastOnSpeed = speed;
  if (speedMutex) xSemaphoreGive(speedMutex);
  updateTimestamp(); homey_update_req = true; publishMQTTStatus();
}

// Vraagt een MQTT-publicatie aan; de achtergrondtaak voert hem uit.
void publishMQTTStatus() { mqtt_publish_req = true; }

void doPublishMQTT() {
  if (!mqtt_enabled || !mqttClient.connected()) return;
  StaticJsonDocument<256> doc;
  doc["speed"] = currentSpeed; doc["lx_perm"] = LxPermanent; doc["lock"] = (bool)emergency_lock;
  doc["last_change"] = last_change_time; doc["override_remaining"] = getOverrideRemainingSeconds();
  doc["schedule"] = (bool)schedule_enabled;
  char buffer[256]; serializeJson(doc, buffer);
  mqttClient.publish(mqtt_state_topic, buffer, true);
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  // Home Assistant is (opnieuw) gestart: discovery en status opnieuw sturen
  if (strcmp(topic, HA_PREFIX "/status") == 0) {
    if (length == 6 && memcmp(payload, "online", 6) == 0) { ha_discovery_req = true; mqtt_publish_req = true; }
    return;
  }
  // Genegeerde opdracht: status opnieuw sturen, zodat Home Assistant de echte stand terugzet.
  if (emergency_lock) { mqtt_publish_req = true; return; }
  StaticJsonDocument<256> doc;
  if (deserializeJson(doc, payload, length)) return;
  // {"schedule": true/false} zet het weekprogramma aan of uit
  if (doc["schedule"].is<bool>()) {
    schedule_enabled = doc["schedule"].as<bool>();
    scheduleSaveReq = true;              // Opslaan + huidig schakelmoment toepassen gebeurt in loop()
    mqtt_publish_req = true;
  }
  // {"state": "ON"/"OFF"} (Home Assistant fan): aan = laatst gebruikte stand
  if (doc["state"].is<const char*>()) {
    const char* st = doc["state"];
    if (getOverrideRemainingSeconds() > 0) { mqtt_publish_req = true; return; }
    if (strcasecmp(st, "OFF") == 0) setVentilationSpeed(0, "mqtt");
    else if (strcasecmp(st, "ON") == 0 && currentSpeed == 0) setVentilationSpeed(lastOnSpeed, "mqtt");
  }
  if (doc.containsKey("speed") && doc["speed"].is<int>()) {   // Geen tekst als "high" -> anders 0 = UIT
    int target = doc["speed"];
    if (getOverrideRemainingSeconds() > 0) { mqtt_publish_req = true; return; }
    if (target >= 0 && target <= 3) setVentilationSpeed(target, "mqtt");
  }
}

// ==================== HOME ASSISTANT MQTT DISCOVERY ====================
// Publiceert (retained) de configuratie onder homeassistant/<component>/<uid>/<object>/config.
// Home Assistant maakt daarmee automatisch één apparaat met alle entiteiten aan.
bool haPublish(const HaEntity& e, JsonDocument* doc) {
  String topic = String(HA_PREFIX) + "/" + e.component + "/" + dev_uid + "/" + e.object + "/config";
  if (!doc) return mqttClient.publish(topic.c_str(), "", true);   // Leeg + retained = entiteit verwijderen
  String out; serializeJson(*doc, out);
  bool ok = mqttClient.publish(topic.c_str(), out.c_str(), true);
  if (!ok) Serial.printf("HA discovery mislukt: %s (%u bytes)\n", topic.c_str(), out.length());
  return ok;
}

void haCommon(JsonDocument& doc, const HaEntity& e, const char* name) {
  doc.clear();
  if (name) doc["name"] = name; else doc["name"] = nullptr;   // null = naam van het apparaat
  doc["unique_id"] = String(dev_uid) + "_" + e.object;
  doc["availability_topic"] = mqtt_avail_topic;
  doc["state_topic"] = mqtt_state_topic;
  JsonObject dev = doc.createNestedObject("device");
  dev.createNestedArray("identifiers").add(dev_uid);
  dev["name"] = custom_hostname;
  dev["manufacturer"] = "MoreSense";
  dev["model"] = "SmartSwitch";
  dev["sw_version"] = FIRMWARE_VERSION;
  dev["configuration_url"] = "http://" + WiFi.localIP().toString() + "/";
}

void publishHADiscovery() {
  if (!mqttClient.connected() || dev_uid[0] == '\0') return;
  if (!ha_discovery) {   // Uitgeschakeld: eerder aangemaakte entiteiten weer verwijderen
    for (const HaEntity& e : HA_ENTITIES) haPublish(e, nullptr);
    return;
  }
  DynamicJsonDocument doc(1536);

  // Ventilator: aan/uit + 3 standen (Laag/Midden/Hoog = 33/66/100%)
  haCommon(doc, HA_ENTITIES[0], nullptr);
  doc["icon"] = "mdi:fan";
  doc["command_topic"] = mqtt_command_topic;
  doc["command_template"] = "{\"state\":\"{{ value }}\"}";
  doc["state_value_template"] = "{{ 'ON' if value_json.speed > 0 else 'OFF' }}";
  doc["percentage_state_topic"] = mqtt_state_topic;
  doc["percentage_value_template"] = "{{ value_json.speed }}";
  doc["percentage_command_topic"] = mqtt_command_topic;
  doc["percentage_command_template"] = "{\"speed\":{{ value }}}";
  doc["speed_range_min"] = 1;
  doc["speed_range_max"] = 3;
  haPublish(HA_ENTITIES[0], &doc);

  // Stand als keuzelijst (handig in automatiseringen)
  haCommon(doc, HA_ENTITIES[1], "Stand");
  doc["icon"] = "mdi:fan-speed-2";
  doc["command_topic"] = mqtt_command_topic;
  JsonArray opts = doc.createNestedArray("options");
  for (int i = 0; i < 4; i++) opts.add(SPEED_NAME[i]);
  doc["value_template"] = "{{ ['UIT','Laag','Midden','Hoog'][value_json.speed | int(0)] }}";
  doc["command_template"] = "{% set m = {'UIT':0,'Laag':1,'Midden':2,'Hoog':3} %}{\"speed\":{{ m[value] }}}";
  haPublish(HA_ENTITIES[1], &doc);

  // Weekprogramma aan/uit
  haCommon(doc, HA_ENTITIES[2], "Weekprogramma");
  doc["icon"] = "mdi:calendar-clock";
  doc["command_topic"] = mqtt_command_topic;
  doc["payload_on"] = "{\"schedule\":true}";
  doc["payload_off"] = "{\"schedule\":false}";
  doc["state_on"] = "ON";
  doc["state_off"] = "OFF";
  doc["value_template"] = "{{ 'ON' if value_json.schedule else 'OFF' }}";
  haPublish(HA_ENTITIES[2], &doc);

  // Noodvergrendeling (spanning op L1, L2 en L3 tegelijk)
  haCommon(doc, HA_ENTITIES[3], "Noodvergrendeling");
  doc["device_class"] = "problem";
  doc["entity_category"] = "diagnostic";
  doc["value_template"] = "{{ 'ON' if value_json.lock else 'OFF' }}";
  haPublish(HA_ENTITIES[3], &doc);

  // Resterende tijd van de handmatige bediening (override)
  haCommon(doc, HA_ENTITIES[4], "Override resterend");
  doc["icon"] = "mdi:timer-outline";
  doc["device_class"] = "duration";
  doc["unit_of_measurement"] = "s";
  doc["value_template"] = "{{ value_json.override_remaining }}";
  haPublish(HA_ENTITIES[4], &doc);

  // Tijdstip van de laatste standwijziging
  haCommon(doc, HA_ENTITIES[5], "Laatste wijziging");
  doc["icon"] = "mdi:clock-outline";
  doc["entity_category"] = "diagnostic";
  doc["value_template"] = "{{ value_json.last_change }}";
  haPublish(HA_ENTITIES[5], &doc);
}
// ==================== EINDE HOME ASSISTANT ====================

void onDimChange() {
  if (emergency_lock) { homey_update_req = true; return; }
  float val = Homey.value.toFloat();
  // 0% = UIT, 1-33% = LAAG, 34-66% = MIDDEN, 67-100% = HOOG
  int stand;
  if (val <= 0.005f) stand = 0;
  else { stand = (int)ceilf(val * 3.0f - 0.0001f); if (stand < 1) stand = 1; if (stand > 3) stand = 3; }
  if (getOverrideRemainingSeconds() > 0) { homey_update_req = true; return; }
  setVentilationSpeed(stand, "homey");
}

const char index_html[] PROGMEM = R"rawliteral(
<!DOCTYPE HTML><html><head><meta charset="utf-8"><title>MoreSense Smart Ventilatie</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html {font-family: Arial; text-align: center; background: #f4f4f9; color: #333;}
  .container {max-width: 400px; margin: auto; padding: 20px;}
  .btn {display: block; width: 100%; margin: 15px 0; padding: 20px; font-size: 1.2rem; cursor: pointer; border-radius: 12px; border: none; box-shadow: 0 4px #999; box-sizing: border-box;}
  .off {background: #e74c3c; color: white;} .on {background: #2ecc71; color: white;}
  .active {border: 4px solid #34495e; font-weight: bold; transform: translateY(2px); box-shadow: 0 2px #666;}
  .info {font-size: 0.85rem; color: #666; margin-top: 20px; border-top: 1px solid #ccc; padding-top: 10px; line-height:1.6;}
  .ovr {color: #e67e22; font-weight: bold; display: block; margin-bottom: 10px;}
  .stat-on {color: green; font-weight: bold;} .stat-off {color: red; font-weight: bold;}
  #overlay { position: fixed; display: none; width: 100%; height: 100%; top: 0; left: 0; right: 0; bottom: 0; background-color: rgba(0,0,0,0.85); z-index: 1000; color: white; padding-top: 80px; }
</style></head>
<body>
<div id="overlay"><div class="container"><h3>Afstandsbediening Koppelen</h3><p>Houd de bovenste knop (Stand UIT) van de AB minimaal vijf seconden ingedrukt totdat de led snel begint te knipperen.</p><h1 id="modal_timer" style="font-size:4rem; margin:20px 0;">120</h1><button class="btn off" onclick="location.href='/'">Annuleren</button></div></div>
<div class="container">
  <h2>Ventilatie Controle</h2>
  <div id="lock_msg" style="display:none; color:white; background:red; padding:10px; border-radius:10px; font-weight:bold; margin-bottom:10px;">⚠️ GEVAAR: Foutieve aansluiting!</div>
  <span id="ovr_msg" class="ovr" style="display:none;">Override actief: <span id="ovr_time">0</span>s</span>
  <p>Status: <strong id="st">Laden...</strong></p>
  <p style="font-size:0.9rem; margin-top:-8px;"><a href="/schedule" id="sched" style="color:#3498db; text-decoration:none;">Weekprogramma...</a></p>
  <button class="btn off" onclick="setSpeed(0)" id="btn0">UIT</button>
  <button class="btn on" onclick="setSpeed(1)" id="btn1">Laag</button>
  <button class="btn on" onclick="setSpeed(2)" id="btn2">Midden</button>
  <button class="btn on" onclick="setSpeed(3)" id="btn3">Hoog</button>
  <div class="info">
    Datum en tijd: <strong id="clock">...</strong><br>
    WiFi: <span id="ssid">...</span> <span id="rssi"></span><br>
    MQTT Status: <span id="mqtt_stat">...</span><br>
    IP: <span id="ip">...</span> | MAC: <span id="mac">...</span><br>
    Laatste AB actie: <strong id="last_ab">...</strong><br>
    Resterende override: <span id="lc">0</span>s | Versie: <span id="ver">...</span><br><br>
    <a href="/setup" style="color:#3498db; text-decoration:none; font-weight:bold;">Instellingen</a>
  </div>
</div>
<script>
var pairingActive = false; var timeLeft = 120;
var names = ["UIT","LAAG","MIDDEN","HOOG"];
function setSpeed(s){ fetch('/set?speed='+s+'&source=web').then(() => updateStatus()); }
function updateStatus(){
  fetch('/status_api').then(r=>r.json()).then(data=>{
    if(pairingActive){
      timeLeft--; document.getElementById('modal_timer').innerText = timeLeft;
      if(data.just_paired){ pairingActive = false; alert("AB succesvol gekoppeld!"); location.href='/setup'; return; }
      if(timeLeft <= 0){ alert("Koppelen mislukt: Tijd verstreken."); location.href='/setup'; return; }
    }
    document.getElementById('lock_msg').style.display = data.lock ? 'block' : 'none';
    for(let i=0; i<=3; i++){ document.getElementById('btn'+i).classList.remove('active'); }
    var b = document.getElementById('btn'+data.speed); if(b){ b.classList.add('active'); }
    document.getElementById('st').innerText = data.lock ? "VERGRENDELD" : (names[data.speed] || "?");
    document.getElementById('ssid').innerText = data.ssid; document.getElementById('rssi').innerText = data.rssi;
    document.getElementById('ip').innerText = data.ip; document.getElementById('mac').innerText = data.mac;
    document.getElementById('lc').innerText = data.override_remaining; document.getElementById('ver').innerText = data.version;
    document.getElementById('last_ab').innerText = data.last_remote;
    document.getElementById('clock').innerText = data.time;
    document.getElementById('sched').innerText = data.schedule ? ('📅 Weekprogramma aan' + (data.next ? ' · volgende: ' + data.next : '')) : '📅 Weekprogramma uit';
    const mStat = document.getElementById('mqtt_stat');
    if(data.mqtt_conn){ mStat.innerText = "Verbonden"; mStat.className = "stat-on"; } else { mStat.innerText = "Niet verbonden"; mStat.className = "stat-off"; }
    if(data.override_remaining > 0){ document.getElementById('ovr_msg').style.display = 'block'; document.getElementById('ovr_time').innerText = data.override_remaining; } else { document.getElementById('ovr_msg').style.display = 'none'; }
  }).catch(e=>{});
}
window.onload = function(){ if(new URLSearchParams(window.location.search).has('pair')){ pairingActive=true; document.getElementById('overlay').style.display='block'; fetch('/pair', {method:'POST'}); } setInterval(updateStatus, 1000); updateStatus(); };
</script></body></html>
)rawliteral";

const char schedule_html[] PROGMEM = R"rawliteral(
<!DOCTYPE HTML><html><head><meta charset="utf-8"><title>Weekprogramma</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html {font-family: Arial; background: #f4f4f9; color: #333;}
  .c {max-width: 480px; margin: auto; padding: 16px;}
  h2 {text-align: center;}
  .card {background: white; border-radius: 12px; padding: 16px; margin-bottom: 16px; box-shadow: 0 2px 5px rgba(0,0,0,0.1);}
  .row {display: flex; align-items: center; gap: 8px; margin: 7px 0; cursor: pointer;}
  .lbl {width: 28px; font-weight: bold;}
  .bar {position: relative; flex: 1; height: 28px; border-radius: 6px; overflow: hidden; background: #eee;}
  .row.sel .bar {outline: 3px solid #34495e;}
  .seg {position: absolute; top: 0; bottom: 0;}
  .ticks {display: flex; justify-content: space-between; margin-left: 36px; font-size: 0.7rem; color: #888;}
  .legend {margin-top: 10px;} .legend span {display: inline-block; padding: 3px 9px; border-radius: 4px; margin: 2px; font-size: 0.8rem;}
  .pt {display: flex; gap: 6px; align-items: center; margin: 8px 0;}
  .pt input, .pt select {padding: 9px; font-size: 1rem; border: 1px solid #ccc; border-radius: 6px; flex: 1; min-width: 0;}
  .del {background: #e74c3c; color: white; border: none; border-radius: 6px; padding: 9px 13px; font-size: 1rem; cursor: pointer;}
  .btn {display: block; width: 100%; padding: 14px; border: none; border-radius: 8px; font-size: 1rem; font-weight: bold; color: white; background: #3498db; margin: 8px 0; cursor: pointer;}
  .save {background: #2ecc71;} .grey {background: #7f8c8d;}
  .days label {display: inline-block; margin: 5px 8px 5px 0;}
  .sw {display: flex; justify-content: space-between; align-items: center;}
  .msg {font-size: 0.85rem; color: #666; margin-top: 6px;}
</style></head><body><div class="c">
<h2>Weekprogramma</h2>
<div class="card">
  <div class="sw"><b>Programma actief</b><input type="checkbox" id="en" style="width:26px; height:26px;" onchange="dirty()"></div>
  <div class="msg" id="tinfo">Tijd: ...</div><div class="msg" id="next"></div>
  <div class="msg">Handmatig bedienen (schakelaar, AB, web, Homey, MQTT) geldt tot het volgende schakelmoment.</div>
</div>
<div class="card">
  <div id="week"></div>
  <div class="ticks"><span>0</span><span>6</span><span>12</span><span>18</span><span>24</span></div>
  <div class="legend" id="legend"></div>
  <div class="msg">Gestreept = de laatste stand van de vorige dag loopt door tot het eerste schakelmoment.</div>
  <div class="msg">Tik op een dag om schakelmomenten toe te voegen of te wijzigen.</div>
</div>
<div class="card" id="editor" style="display:none">
  <h3 id="dtitle" style="margin-top:0;"></h3>
  <div id="pts"></div>
  <button class="btn" onclick="addPt()">+ Schakelmoment</button>
  <div class="msg"><b>Kopieer deze dag naar:</b></div>
  <div class="days" id="cpdays"></div>
  <button class="btn grey" onclick="copyDay()">Kopieer</button>
  <button class="btn grey" onclick="clearDay()">Wis deze dag</button>
</div>
<button class="btn save" id="savebtn" onclick="save()">Opslaan</button>
<a href="/" style="text-decoration:none; color:#3498db; font-weight:bold; display:block; text-align:center; margin-top:10px;">&larr; Terug naar Home</a>
</div>
<script>
var D=["Ma","Di","Wo","Do","Vr","Za","Zo"], DL=["Maandag","Dinsdag","Woensdag","Donderdag","Vrijdag","Zaterdag","Zondag"];
var S=["UIT","Laag","Midden","Hoog"], C=["#bdc3c7","#a9dfbf","#52be80","#1e8449"];
var sch=[[],[],[],[],[],[],[]], sel=-1, changed=false;
function pad(n){ return (n<10?'0':'')+n; }
function fmt(m){ return pad(Math.floor(m/60))+':'+pad(m%60); }
function dirty(){ changed=true; document.getElementById('savebtn').innerText='Opslaan *'; }
function sortDay(d){ sch[d].sort(function(a,b){ return a[0]-b[0]; }); }
function startSpeed(d){ for(var k=1;k<=7;k++){ var p=sch[(d-k+7)%7]; if(p.length) return p[p.length-1][1]; } return -1; }
function drawWeek(){
  var h='';
  for(var d=0; d<7; d++){
    var segs='', s=startSpeed(d), from=0, pts=sch[d];
    for(var i=0; i<=pts.length; i++){
      var to = (i<pts.length) ? pts[i][0] : 1440;
      // Het deel vóór het eerste schakelmoment van de dag loopt door van de vorige dag: gestreept tonen
      var bg = (i==0) ? 'repeating-linear-gradient(135deg,'+C[s]+' 0 6px,#ffffff 6px 10px)' : C[s];
      if(to>from && s>=0) segs+='<div class="seg" style="left:'+(from/14.4)+'%; width:'+((to-from)/14.4)+'%; background:'+bg+'"></div>';
      if(i<pts.length){ from=pts[i][0]; s=pts[i][1]; }
    }
    h+='<div class="row'+(d==sel?' sel':'')+'" onclick="pick('+d+')"><span class="lbl">'+D[d]+'</span><div class="bar">'+segs+'</div></div>';
  }
  document.getElementById('week').innerHTML=h;
}
function pick(d){ sel=d; drawWeek(); drawEd(); document.getElementById('editor').scrollIntoView({behavior:'smooth'}); }
function drawEd(){
  var e=document.getElementById('editor');
  if(sel<0){ e.style.display='none'; return; }
  e.style.display='block';
  document.getElementById('dtitle').innerText=DL[sel]+' ('+sch[sel].length+'/8)';
  var h='';
  sch[sel].forEach(function(p,i){
    h+='<div class="pt"><input type="time" value="'+fmt(p[0])+'" onchange="setT('+i+',this.value)"><select onchange="setS('+i+',this.value)">';
    for(var j=0;j<4;j++) h+='<option value="'+j+'"'+(j==p[1]?' selected':'')+'>'+S[j]+'</option>';
    h+='</select><button class="del" onclick="delPt('+i+')">&#10005;</button></div>';
  });
  if(!sch[sel].length) h='<div class="msg">Geen schakelmomenten: de laatste stand van de vorige dag loopt door.</div>';
  document.getElementById('pts').innerHTML=h;
  var c='';
  for(var d=0; d<7; d++){ if(d!=sel) c+='<label><input type="checkbox" class="cp" value="'+d+'"> '+D[d]+'</label>'; }
  c+='<label><input type="checkbox" onchange="var a=document.querySelectorAll(\'.cp\'); for(var i=0;i<a.length;i++) a[i].checked=this.checked;"> <b>Alle</b></label>';
  document.getElementById('cpdays').innerHTML=c;
}
function setT(i,v){ if(!v) return; var a=v.split(':'); sch[sel][i][0]=parseInt(a[0],10)*60+parseInt(a[1],10); sortDay(sel); dirty(); drawWeek(); drawEd(); }
function setS(i,v){ sch[sel][i][1]=parseInt(v,10); dirty(); drawWeek(); }
function delPt(i){ sch[sel].splice(i,1); dirty(); drawWeek(); drawEd(); }
function addPt(){
  if(sch[sel].length>=8){ alert('Maximaal 8 schakelmomenten per dag.'); return; }
  var n=sch[sel].length, m = n ? Math.min(sch[sel][n-1][0]+60, 1439) : 420;
  sch[sel].push([m,1]); sortDay(sel); dirty(); drawWeek(); drawEd();
}
function copyDay(){
  var a=document.querySelectorAll('.cp'), n=0;
  for(var i=0;i<a.length;i++){ if(a[i].checked){ var d=parseInt(a[i].value,10); sch[d]=sch[sel].map(function(p){ return [p[0],p[1]]; }); n++; } }
  if(!n){ alert('Kies eerst een of meer dagen.'); return; }
  dirty(); drawWeek(); drawEd();
}
function clearDay(){ if(confirm('Alle schakelmomenten van '+DL[sel]+' wissen?')){ sch[sel]=[]; dirty(); drawWeek(); drawEd(); } }
function info(j){
  document.getElementById('tinfo').innerText = j.time_ok ? ('Datum en tijd in de switch: '+j.time.replace(/:\d\d$/,'')) : 'Tijd onbekend: controleer de tijdservers onder Instellingen. Het programma wacht tot de tijd bekend is.';
  document.getElementById('next').innerText = (j.en && j.next) ? ('Volgende schakelmoment: '+j.next) : '';
}
function load(){
  fetch('/schedule_api').then(function(r){ return r.json(); }).then(function(j){
    sch=j.d; document.getElementById('en').checked=j.en; info(j); changed=false; drawWeek(); drawEd();
  });
}
function save(){
  for(var d=0; d<7; d++){ for(var i=1;i<sch[d].length;i++){ if(sch[d][i][0]==sch[d][i-1][0]){ alert(DL[d]+' heeft twee schakelmomenten op hetzelfde tijdstip. Pas dit eerst aan.'); return; } } }
  fetch('/schedule_api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({en:document.getElementById('en').checked,d:sch})})
  .then(function(r){ if(!r.ok) throw 0; return r.json(); })
  .then(function(j){ changed=false; info(j); var b=document.getElementById('savebtn'); b.innerText='Opgeslagen'; setTimeout(function(){ b.innerText='Opslaan'; },2000); })
  .catch(function(){ alert('Opslaan mislukt.'); });
}
window.onbeforeunload=function(){ if(changed) return 'Wijzigingen zijn nog niet opgeslagen.'; };
window.onload=function(){
  var L=''; for(var i=0;i<4;i++) L+='<span style="background:'+C[i]+'; color:'+(i==3?'#fff':'#333')+'">'+S[i]+'</span>';
  document.getElementById('legend').innerHTML=L;
  load();
  setInterval(function(){ fetch('/schedule_api').then(function(r){ return r.json(); }).then(function(j){ info(j); }); }, 30000);
};
</script></body></html>
)rawliteral";

void handleSetup() {
  int n = WiFi.scanNetworks(); String currentSSID = WiFi.SSID();
  String html = "<!DOCTYPE html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><style>";
  html += "html {font-family: Arial; text-align: center; background: #f4f4f9;} .container {max-width: 400px; margin: auto; padding: 20px;}";
  html += ".card {background: white; padding: 20px; border-radius: 12px; margin-bottom: 20px; text-align: left; box-shadow: 0 2px 5px rgba(0,0,0,0.1);}";
  html += "input, select {display: block; width: 100%; padding: 12px; margin: 10px 0; border: 1px solid #ccc; border-radius: 6px; box-sizing: border-box;}";
  html += ".btn {display: block; width: 100%; padding: 15px; background: #3498db; color: white; border: none; border-radius: 8px; cursor: pointer; font-size: 1rem; font-weight: bold; margin-bottom: 10px; text-decoration:none; text-align:center; box-sizing: border-box;}";
  html += ".btn-ok {background:#2ecc71; color:white; border:none; border-radius:4px; cursor:pointer;} .btn-ok:disabled { background: #ccc; opacity: 0.5; cursor: default; }";
  html += ".flex-row {display: flex; align-items: center; justify-content: space-between; gap: 10px; margin: 10px 0;} .btn-update {background: #f39c12;} .btn-reset {background: #e74c3c;} .btn-restart {background: #2c3e50;}";
  html += ".prg-outer { width: 100%; background: #eee; border-radius: 10px; height: 25px; margin: 10px 0; display: none; overflow: hidden; }";
  html += ".prg-inner { width: 0%; height: 100%; background: #2ecc71; transition: width 0.1s; }";
  html += "</style></head><body><div class='container'>";
  html += "<div class='card'><h2>Afstandsbedieningen</h2><a href='/?pair=1' class='btn' style='width:100%;'>Nieuwe AB Koppelen</a>";
  for(int i=0; i<MAX_REMOTES; i++){ if(pairedRemotes[i] != ""){
    String id = String(i);
    html += "<form action='/rename_remote' method='POST' style='border-bottom:1px solid #eee; padding-bottom:10px; margin-bottom:10px;'>";
    html += "<input type='hidden' name='id' value='" + id + "'>";
    html += "<div style='display:flex; justify-content:space-between; align-items:center; gap:10px;'>";
    html += "<div style='flex:1; text-align:left; line-height:1.2;'><small style='color:#666;'>MAC:</small><br><small>" + htmlEscape(pairedRemotes[i]) + "</small><br><a href='/del_remote?id=" + id + "' style='color:red; text-decoration:none; font-size:0.75rem; font-weight:bold;'>Wis</a></div>";
    html += "<div style='flex:1; display:flex; gap:5px;'><input id='in" + id + "' name='name' maxlength='30' value='" + htmlEscape(remoteNames[i]) + "' oninput='document.getElementById(\"bt" + id + "\").disabled=(this.value==this.defaultValue)' style='margin:0; padding:8px;'><input type='submit' id='bt" + id + "' value='OK' class='btn-ok' disabled style='width:42px; padding:0; margin:0;'></div>";
    html += "</div></form>";
  } }
  html += "</div><div class='card'><h2>Netwerk</h2><form action='/save' method='POST'>Hostname:<input name='hn' maxlength='39' value='" + htmlEscape(String(custom_hostname)) + "'><input type='submit' value='Opslaan' class='btn'></form></div>";
  html += "<div class='card'><h2>MQTT</h2><form action='/save_mqtt' method='POST'><label class='flex-row'><span>MQTT Actief</span><input type='checkbox' name='me' value='1' " + String(mqtt_enabled?"checked":"") + " style='width:24px; height:24px;'></label>";
  html += "Server:<input name='ms' maxlength='39' value='" + htmlEscape(String(mqtt_server)) + "'>Poort:<input name='mp' type='number' value='" + String(mqtt_port) + "'>User:<input name='mu' maxlength='39' value='" + htmlEscape(String(mqtt_user)) + "'>";
  html += "Pass:<input name='mw' type='password' maxlength='39' value='' placeholder='" + String(strlen(mqtt_pass) > 0 ? "(ongewijzigd laten)" : "") + "'>";
  html += "State Topic:<input type='text' name='mst' maxlength='63' value='" + htmlEscape(String(mqtt_state_topic)) + "'>Command Topic:<input type='text' name='mct' maxlength='63' value='" + htmlEscape(String(mqtt_command_topic)) + "'>";
  html += "<label class='flex-row'><span>Home Assistant discovery</span><input type='checkbox' name='hd' value='1' " + String(ha_discovery?"checked":"") + " style='width:24px; height:24px;'></label><input type='submit' value='MQTT Opslaan' class='btn'></form></div>";
  html += "<div class='card'><h2>WiFi Wijzigen</h2><form action='/save_wifi' method='POST'>Netwerk:<select name='ssid'>";
  for (int i = 0; i < n; ++i) { String s = WiFi.SSID(i); html += "<option value='" + htmlEscape(s) + "'" + (s==currentSSID?" selected":"") + ">" + htmlEscape(s) + "</option>"; }
  html += "</select>Wachtwoord:<input type='password' name='pass'><input type='submit' value='Verbinden' class='btn'></form></div>";
  // --- Tijd: tijdservers en tijdzone ---
  {
    String nowTxt = "Onbekend (nog geen verbinding met een tijdserver)";
    if (timeValid()) {
      time_t now = time(nullptr); struct tm t; localtime_r(&now, &t);
      char b[40]; strftime(b, sizeof(b), "%d-%m-%Y %H:%M", &t);
      nowTxt = String(b);
      if (ntpSynced) nowTxt += " (gesynchroniseerd " + String((millis() - lastNtpSyncMillis) / 60000) + " min geleden)";
    }
    String tz = String(tz_info);
    bool isCustom = (strcmp(tz_name, "custom") == 0);
    html += "<div class='card'><h2>Tijd</h2><p style='font-size:0.9rem;'>Datum en tijd in de switch: <b>" + nowTxt + "</b></p>";
    html += "<form action='/save_time' method='POST'>Tijdserver 1:<input name='ntp1' maxlength='63' value='" + htmlEscape(String(ntp_server1)) + "'>";
    html += "Tijdserver 2:<input name='ntp2' maxlength='63' value='" + htmlEscape(String(ntp_server2)) + "'>";
    html += "Land / tijdzone:<select name='tzkey' onchange=\"document.getElementById('tzc').style.display=(this.value=='custom')?'block':'none';\">";
    for (int i = 0; i < TZ_COUNT; i++) {
      bool selz = (strcmp(tz_name, TZ_TABLE[i].key) == 0);
      html += "<option value='" + String(TZ_TABLE[i].key) + "'" + (selz ? " selected" : "") + ">" + TZ_TABLE[i].label + "</option>";
    }
    html += "<option value='custom'" + String(isCustom ? " selected" : "") + ">Aangepast (POSIX-notatie)</option></select>";
    html += "<div id='tzc' style='display:" + String(isCustom ? "block" : "none") + ";'>POSIX-tijdzone:<input name='tz' maxlength='63' value='" + htmlEscape(tz) + "'></div>";
    html += "<small style='color:#666;'>Tip: zonder internet kun je hier het IP-adres van je router, NAS of Home Assistant invullen als die een tijdserver (NTP) heeft.</small>";
    html += "<input type='submit' value='Opslaan' class='btn'></form></div>";
  }
  html += "<div class='card'><h2>Instellingen</h2><form action='/save_config' method='POST'>Override (minuten):<input type='number' min='0' max='1440' name='ovr_min' value='" + String(manual_override_minutes) + "'>";
  html += "Type Box:<select name='lxp'><option value='1'" + String(LxPermanent!=3?" selected":"") + ">L1 Permanent (Itho Daalderop, Duco)</option><option value='3'" + String(LxPermanent==3?" selected":"") + ">L3 Permanent (Orcon, Zehnder)</option></select>";
  html += "<small style='color:#666;'>Moet overeenkomen met de stand van de keuzeschakelaar bovenop de switch (stand 1 = L1, stand 2 = L3).</small>";
  html += "<label class='flex-row'><span>Muurschakelaar: Midden en Hoog omwisselen</span><input type='checkbox' name='swap' value='1' " + String(swap_mid_high ? "checked" : "") + " style='width:24px; height:24px;'></label>";
  html += "<small style='color:#666;'>Aanvinken als stand 2 van de muurschakelaar Hoog geeft en stand 3 Midden.</small>";
  html += "<label class='flex-row'><span>Homey Actief</span><input type='checkbox' name='hy_en' value='1' " + String(homey_enabled?"checked":"") + " style='width:24px; height:24px;'></label><input type='submit' value='Opslaan' class='btn'></form></div>";
  html += "<div class='card'><h2>Systeem</h2><form id='upf'><input type='file' id='upfile' accept='.bin'><input type='button' value='Update' class='btn btn-update' onclick='doUp()'></form><div id='prgo' class='prg-outer'><div id='prgi' class='prg-inner'></div></div><div id='prglbl' style='text-align:center; display:none; font-size:0.8rem; margin-top:5px;'>0%</div><hr><form action='/restart' method='POST'><input type='submit' value='Herstarten' class='btn btn-restart'></form><hr><form action='/factory_reset' method='POST' onsubmit='return confirm(\"Wissen?\")'><input type='submit' value='Factory Reset' class='btn btn-reset'></form></div>";
  html += "<script>function doUp(){ var f=document.getElementById('upfile').files[0]; if(!f)return; var fd=new FormData(); fd.append('update', f); var x=new XMLHttpRequest(); x.upload.addEventListener('progress', function(e){ if(e.lengthComputable){ var p=Math.round((e.loaded/e.total)*100); document.getElementById('prgo').style.display='block'; document.getElementById('prgi').style.width=p+'%'; document.getElementById('prglbl').style.display='block'; document.getElementById('prglbl').innerText=p+'%'; } }); x.onreadystatechange=function(){ if(x.readyState==4){ if(x.status==200){ alert('Gelukt! Systeem herstart.'); location.href='/'; } else { alert('Update mislukt: '+x.responseText); } } }; x.open('POST', '/update'); x.send(fd); }</script>";
  html += "<a href='/' style='text-decoration:none; color:#3498db; font-weight:bold; display:block; text-align:center;'>&larr; Terug naar Home</a></div></body></html>";
  WiFi.scanDelete();
  server.send(200, "text/html; charset=utf-8", html);
}

void setup() {
  Serial.begin(115200);
  speedMutex = xSemaphoreCreateMutex();
  espNowQueue = xQueueCreate(10, sizeof(EspNowEvent));

  pinMode(LED_PIN, OUTPUT); pinMode(BUTTON_PIN, INPUT_PULLUP);
  pinMode(RELAY_1, OUTPUT); digitalWrite(RELAY_1, LOW);
  pinMode(RELAY_2, OUTPUT); digitalWrite(RELAY_2, LOW);
  pinMode(RELAY_3, OUTPUT); digitalWrite(RELAY_3, LOW);
  pinMode(RELAY_4, OUTPUT); digitalWrite(RELAY_4, LOW);
  pinMode(SW_1, INPUT_PULLUP); pinMode(SW_2, INPUT_PULLUP); pinMode(SW_3, INPUT_PULLUP);

  if (!LittleFS.begin(true)) Serial.println("FS Error");
  loadSettings();
  loadSchedule();

  // 1) Ventilatie meteen laten draaien, nog vóór WiFi (ook als WiFi nog niet is ingesteld).
  uint8_t m1 = readSwitchMask();
  delay(100);
  uint8_t m2 = readSwitchMask();
  autoDetectPermanentPhase(m2);
  int ph = logicalFromMask(m2);
  lastSwitchMask = m2; lastSwitchPos = ph;
  if (ph == 99 && logicalFromMask(m1) == 99) {
    triggerEmergencyLock();              // Relais blijven uit: R1 wordt niet eerst kort ingeschakeld
    lastPhysicalSpeed = 99;
  } else {
    if (ph == 99) ph = 0;                // Eenmalige afwijking: loop() beoordeelt opnieuw
    lastPhysicalSpeed = ph;              // Ruwe stand (0 blijft 0), zodat er na herstart geen override start
    setVentilationSpeed(mapSwitchSpeed(ph), "initial");
  }
  lastPhysicalChangeMillis = millis();

  // 2) WiFi
  WiFi.persistent(true);
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(custom_hostname);
  delay(100);
  sntp_set_time_sync_notification_cb(ntpSyncCallback);
  configTzTime(tz_info, ntp_server1, strlen(ntp_server2) > 0 ? ntp_server2 : nullptr);

  wifi_config_t conf;
  esp_wifi_get_config(WIFI_IF_STA, &conf);

  if (strlen((const char*)conf.sta.ssid) == 0) {
    Serial.println("Geen NVS WiFi gevonden. Start Portal (niet-blokkerend).");
    wm.setConfigPortalBlocking(false);
    if (!wm.autoConnect("Ventilatie_Config_AP")) portalActive = true;
  } else {
    Serial.println("NVS WiFi aanwezig. Verbinden op achtergrond...");
    WiFi.begin();
  }

  if (esp_now_init() == ESP_OK) { esp_now_register_recv_cb(OnDataRecv); }
  mqttClient.setCallback(mqttCallback);
  mqttClient.setBufferSize(1536);            // Discovery-berichten zijn groter dan de standaard 256 bytes
  if (mqtt_enabled) mqttClient.setServer(mqtt_server, mqtt_port);

  server.on("/", []() { if(server.hasArg("pair")) { pairingMode = true; pairingTimeout = millis() + 120000; } server.send(200, "text/html; charset=utf-8", index_html); });
  server.on("/setup", handleSetup);
  server.on("/pair", HTTP_POST, [](){ pairingMode = true; pairingTimeout = millis() + 120000; server.send(200, "text/plain", "OK"); });
  server.on("/rename_remote", HTTP_POST, [](){
    int id = server.arg("id").toInt();
    if (!server.hasArg("id") || id < 0 || id >= MAX_REMOTES || pairedRemotes[id].length() == 0) { sendRedirect("Ongeldige AB"); return; }
    String nm = server.arg("name"); nm.replace("\r", " "); nm.replace("\n", " "); nm.trim();
    if (nm.length() > 30) nm = nm.substring(0, 30);
    if (nm.length() == 0) nm = "AB " + String(id + 1);
    remoteNames[id] = nm; saveSettings(); sendRedirect("Naam gewijzigd");
  });
  server.on("/del_remote", [](){
    int id = server.arg("id").toInt();
    if (!server.hasArg("id") || id < 0 || id >= MAX_REMOTES || pairedRemotes[id].length() == 0) { sendRedirect("Ongeldige AB"); return; }
    uint8_t mac[6];
    if (macFromString(pairedRemotes[id], mac) && esp_now_is_peer_exist(mac)) esp_now_del_peer(mac);
    for (int i = id; i < MAX_REMOTES - 1; i++) { pairedRemotes[i] = pairedRemotes[i+1]; remoteNames[i] = remoteNames[i+1]; }
    pairedRemotes[MAX_REMOTES - 1] = ""; remoteNames[MAX_REMOTES - 1] = "AB " + String(MAX_REMOTES);
    saveSettings(); sendRedirect("AB verwijderd");
  });
  server.on("/save", HTTP_POST, [](){ if(server.hasArg("hn") && server.arg("hn").length() > 0) { strncpy(custom_hostname, server.arg("hn").c_str(), 39); custom_hostname[39] = '\0'; } saveSettings(); sendRedirect("Hostname opgeslagen. Herstarten...", 3000); delay(500); ESP.restart(); });
  server.on("/save_mqtt", HTTP_POST, [](){
    mqtt_enabled = server.hasArg("me");
    strncpy(mqtt_server, server.arg("ms").c_str(), 39); mqtt_server[39] = '\0';
    mqtt_port = server.arg("mp").toInt(); if (mqtt_port <= 0 || mqtt_port > 65535) mqtt_port = 1883;
    strncpy(mqtt_user, server.arg("mu").c_str(), 39); mqtt_user[39] = '\0';
    if (server.arg("mw").length() > 0) { strncpy(mqtt_pass, server.arg("mw").c_str(), 39); mqtt_pass[39] = '\0'; }   // Leeg = ongewijzigd
    strncpy(mqtt_state_topic, server.arg("mst").c_str(), 63); mqtt_state_topic[63] = '\0';
    strncpy(mqtt_command_topic, server.arg("mct").c_str(), 63); mqtt_command_topic[63] = '\0';
    ha_discovery = server.hasArg("hd");
    saveSettings(); sendRedirect("MQTT opgeslagen. Herstarten...", 3000); delay(500); ESP.restart();
  });
  server.on("/save_time", HTTP_POST, [](){
    String n1 = server.arg("ntp1"); n1.trim();
    String n2 = server.arg("ntp2"); n2.trim();
    String key = server.arg("tzkey"); key.trim();
    String tz = "";
    if (key == "custom") { tz = server.arg("tz"); tz.trim(); if (tz.length() < 3) { tz = DEFAULT_TZ; key = "Europe/Amsterdam"; } }
    else {
      for (int i = 0; i < TZ_COUNT; i++) { if (key == TZ_TABLE[i].key) { tz = TZ_TABLE[i].posix; break; } }
      if (tz.length() == 0) { tz = DEFAULT_TZ; key = "Europe/Amsterdam"; }
    }
    if (n1.length() == 0) n1 = DEFAULT_NTP1;
    strncpy(ntp_server1, n1.c_str(), 63); ntp_server1[63] = '\0';
    strncpy(ntp_server2, n2.c_str(), 63); ntp_server2[63] = '\0';
    strncpy(tz_info, tz.c_str(), 63); tz_info[63] = '\0';
    strncpy(tz_name, key.c_str(), 39); tz_name[39] = '\0';
    saveSettings(); sendRedirect("Tijdinstellingen opgeslagen. Herstarten...", 3000); delay(500); ESP.restart();
  });
  server.on("/save_config", HTTP_POST, [](){
    manual_override_minutes = constrain(server.arg("ovr_min").toInt(), 0, 1440);
    int lx = server.arg("lxp").toInt(); LxPermanent = (lx == 3) ? 3 : 1;
    swap_mid_high = server.hasArg("swap");
    homey_enabled = server.hasArg("hy_en");
    saveSettings(); sendRedirect("Instellingen opgeslagen. Herstarten...", 3000); delay(500); ESP.restart();
  });
  server.on("/save_wifi", HTTP_POST, [](){
    pending_ssid = server.arg("ssid"); pending_pass = server.arg("pass");
    if (pending_ssid.length() == 0) { sendRedirect("Geen netwerk gekozen"); return; }
    wifi_change_pending = true;
    sendRedirect("WiFi wordt gewijzigd... Lukt het niet, dan keert de switch na 15 s terug naar het vorige netwerk.", 8000);
  });
  server.on("/restart", HTTP_POST, [](){ sendRedirect("Herstarten...", 5000); delay(1000); ESP.restart(); });
  server.on("/factory_reset", HTTP_POST, [](){ sendRedirect("Resetting...", 5000); wm.resetSettings(); LittleFS.remove("/config.txt"); LittleFS.remove("/remotes.txt"); LittleFS.remove("/remotenames.txt"); delay(1000); ESP.restart(); });
  server.on("/status_api", []() {
    String json = "{\"speed\":" + String(currentSpeed) +
                  ",\"lx_perm\":" + String(LxPermanent) +
                  ",\"lock\":" + String(emergency_lock ? 1 : 0) +
                  ",\"ssid\":\"" + jsonEscape(WiFi.SSID()) +
                  "\",\"rssi\":\"" + getSignalFullStatus() +
                  "\",\"ip\":\"" + WiFi.localIP().toString() +
                  "\",\"mac\":\"" + WiFi.macAddress() +
                  "\",\"last_remote\":\"" + jsonEscape(lastRemoteAction) +
                  "\",\"last_change\":" + String(getSecondsSinceLastPhysicalChange()) +
                  ",\"override_remaining\":" + String(getOverrideRemainingSeconds()) +
                  ",\"mqtt_conn\":" + String(mqtt_is_connected ? 1 : 0) +
                  ",\"just_paired\":" + String(justPairedFlag ? 1 : 0) +
                  ",\"schedule\":" + String(schedule_enabled ? 1 : 0) +
                  ",\"next\":\"" + jsonEscape(schedule_enabled ? scheduleNextText() : String("")) + "\"" +
                  ",\"time_ok\":" + String(timeValid() ? 1 : 0) +
                  ",\"time\":\"" + timeText() + "\"" +
                  ",\"switch_in\":\"" + maskToPhases(lastSwitchMask) + "\"" +
                  ",\"switch_pos\":" + String(lastSwitchPos) +
                  ",\"version\":\"" + String(FIRMWARE_VERSION) + "\"}";
    justPairedFlag = false;
    server.send(200, "application/json", json);
  });
  // --- Weekprogramma ---
  server.on("/schedule", []() { server.send(200, "text/html; charset=utf-8", schedule_html); });
  server.on("/schedule_api", HTTP_GET, []() {
    // Optioneel: /schedule_api?enable=1 of ?enable=0 (bijv. vanuit Homey of Home Assistant)
    if (server.hasArg("enable")) {
      schedule_enabled = (server.arg("enable") == "1" || server.arg("enable") == "true");
      saveSchedule(); lastScheduleKey = -1; publishMQTTStatus();
    }
    server.send(200, "application/json", scheduleApiJson());
  });
  server.on("/schedule_api", HTTP_POST, []() {
    DynamicJsonDocument doc(6144);
    if (deserializeJson(doc, server.arg("plain")) != DeserializationError::Ok) { server.send(400, "text/plain", "Ongeldige JSON"); return; }
    if (!parseScheduleDoc(doc)) { server.send(400, "text/plain", "Ongeldig schema (7 dagen, max. 8 momenten, 00:00-23:59, stand 0-3)"); return; }
    saveSchedule();
    lastScheduleKey = -1;                 // Gewijzigd programma: huidige schakelmoment direct toepassen
    publishMQTTStatus();
    server.send(200, "application/json", scheduleApiJson());
  });
  server.on("/last_change", []() { server.send(200, "text/plain", String(getSecondsSinceLastPhysicalChange())); });
  server.on("/set", []() {
    if (emergency_lock) { server.send(423, "text/plain", "Emergency lock"); return; }
    String a = server.arg("speed"); a.trim();
    if (!server.hasArg("speed") || a.length() != 1 || a[0] < '0' || a[0] > '3') { server.send(400, "text/plain", "Invalid speed (0-3)"); return; }
    int s = a[0] - '0';
    bool fromWeb = (server.arg("source") == "web");
    if (!fromWeb && getOverrideRemainingSeconds() > 0) { server.send(200, "text/plain", "Override active"); return; }
    if (fromWeb) clearOverride();
    setVentilationSpeed(s, fromWeb ? "web" : "http");
    server.send(200, "text/plain", "OK");
  });
  server.on("/update", HTTP_POST, [](){
    bool ok = !Update.hasError();
    server.send(ok ? 200 : 500, "text/plain", ok ? "OK" : "FAIL");
    if (ok) { delay(1000); ESP.restart(); }
  }, [](){
    HTTPUpload& u = server.upload();
    if (u.status == UPLOAD_FILE_START) { if (!Update.begin(UPDATE_SIZE_UNKNOWN)) Update.printError(Serial); }
    else if (u.status == UPLOAD_FILE_WRITE) { if (Update.write(u.buf, u.currentSize) != u.currentSize) Update.printError(Serial); }
    else if (u.status == UPLOAD_FILE_END) { if (!Update.end(true)) Update.printError(Serial); }
    else if (u.status == UPLOAD_FILE_ABORTED) { Update.abort(); }
  });

  // De eigen webserver pas starten als het WiFi-portaal klaar is (beide gebruiken poort 80).
  if (!portalActive) { server.begin(); webServerStarted = true; }
  xTaskCreatePinnedToCore(backgroundTask, "BgTask", 16384, NULL, 1, NULL, 1);
}

void handlePhysicalSwitch() {
  static unsigned long lastSample = 0;
  static int candidate = -1;
  static unsigned long candidateSince = 0;
  if (millis() - lastSample < SWITCH_POLL_MS) return;
  lastSample = millis();

  uint8_t m = readSwitchMask();
  if (autoDetectPermanentPhase(m) && currentSpeed > 0) setVentilationSpeed(currentSpeed, "initial");   // Relais opnieuw toewijzen

  int cp = logicalFromMask(m);
  lastSwitchMask = m; lastSwitchPos = cp;
  if (cp != candidate) { candidate = cp; candidateSince = millis(); return; }
  if (cp == lastPhysicalSpeed || millis() - candidateSince < SWITCH_DEBOUNCE_MS) return;

  lastPhysicalSpeed = cp;
  if (cp == 99) { triggerEmergencyLock(); return; }
  setVentilationSpeed(mapSwitchSpeed(cp), "switch");
  startOverride();
  lastPhysicalChangeMillis = millis();
}

void loop() {
  // WiFi-portaal (niet-blokkerend): ventilatie en schakelaar blijven werken
  if (portalActive) {
    wm.process();
    if (!wm.getConfigPortalActive()) portalActive = false;
  }
  if (!portalActive && !webServerStarted) { server.begin(); webServerStarted = true; }
  if (webServerStarted) server.handleClient();

  processEspNowEvents();
  if (pairingMode && (long)(millis() - pairingTimeout) > 0) pairingMode = false;
  if (should_restart) { delay(2000); ESP.restart(); }

  if (!isButtonPressed && !emergency_lock) {
    if (portalActive) setLedMode(0.15);                                  // Snel knipperen: portaal actief
    else setLedMode(WiFi.status() == WL_CONNECTED ? -1 : 0.5);           // Constant aan / traag knipperen
  }

  // WiFi-watchdog: elke 60 s opnieuw verbinden als er geen verbinding is
  if (!portalActive && !wifi_change_trying) {
    if (WiFi.status() != WL_CONNECTED && (millis() - lastWifiRetry > 60000)) {
        mdnsStarted = false; // Forceer mDNS herstart bij volgende verbinding
        wifi_config_t current_conf;
        esp_wifi_get_config(WIFI_IF_STA, &current_conf);
        if (strlen((const char*)current_conf.sta.ssid) > 0 && !wifi_change_pending) {
          lastWifiRetry = millis();
          WiFi.disconnect();
          delay(100);
          WiFi.begin();
        }
    } else if (WiFi.status() == WL_CONNECTED) {
      lastWifiRetry = millis();
      if (!mdnsStarted) {
        if (MDNS.begin(custom_hostname)) {
          MDNS.addService("http", "tcp", 80);
          mdnsStarted = true;
          Serial.println("mDNS Responder gestart.");
        }
      }
    }
  }

  // WiFi wijzigen (niet-blokkerend, met terugval naar het vorige netwerk)
  if (wifi_change_pending) {
    wifi_change_pending = false;
    previous_ssid = WiFi.SSID(); previous_pass = WiFi.psk();
    WiFi.disconnect(); delay(100);
    WiFi.begin(pending_ssid.c_str(), pending_pass.c_str());
    wifi_change_trying = true; wifi_change_start = millis();
  }
  if (wifi_change_trying) {
    if (WiFi.status() == WL_CONNECTED) {
      wifi_change_trying = false;
      Serial.println("Nieuw WiFi-netwerk verbonden.");
    } else if (millis() - wifi_change_start > WIFI_CHANGE_TIMEOUT) {
      Serial.println("Nieuw WiFi-netwerk mislukt, terug naar het vorige.");
      WiFi.disconnect(); delay(100);
      if (previous_ssid.length() > 0) WiFi.begin(previous_ssid.c_str(), previous_pass.c_str());
      wifi_change_trying = false; lastWifiRetry = millis();
    }
  }

  if (emergency_lock) {
    static unsigned long pT = 0;
    if (millis() - pT > 300) {
      pT = millis();
      digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    }
    forceRelaysOff();
  }
  else {
    handlePhysicalSwitch();
    scheduleTick();
  }

  if (digitalRead(BUTTON_PIN) == LOW) {
      if (!isButtonPressed) { buttonPressStart = millis(); isButtonPressed = true; }
      unsigned long dur = millis() - buttonPressStart;
      if (dur > 20000) setLedMode(0.05);
      else if (dur > 10000) setLedMode(0.2);
  }
  else if (isButtonPressed) {
      unsigned long dur = millis() - buttonPressStart;
      isButtonPressed = false;
      if (dur > 20000) {
          wm.resetSettings(); LittleFS.remove("/config.txt"); LittleFS.remove("/remotes.txt"); LittleFS.remove("/remotenames.txt"); ESP.restart();
      } else if (dur > 10000) {
          WiFi.disconnect(true, true); delay(500); ESP.restart();
      } else if (dur > 50 && dur < 2000 && !emergency_lock) {
          setVentilationSpeed((currentSpeed + 1) % 4, "button");
          clearOverride();
      }
  }
}
