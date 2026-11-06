const int BUTTON1 = 13;
const int BUTTON2 = 14;
const int BUTTON3 = 19;

const int LED1 = 26;
const int LED2 = 27;
const int LED3 = 32;

void setup()
{
    pinMode(BUTTON1, INPUT_PULLUP);
    pinMode(BUTTON2, INPUT_PULLUP);
    pinMode(BUTTON3, INPUT_PULLUP);

    pinMode(LED1, OUTPUT);
    pinMode(LED2, OUTPUT);
    pinMode(LED3, OUTPUT);

    digitalWrite(LED1, LOW);
    digitalWrite(LED2, LOW);
    digitalWrite(LED3, LOW);
}

void loop()
{
    int buttonState1 = digitalRead(BUTTON1);
    int buttonState2 = digitalRead(BUTTON2);
    int buttonState3 = digitalRead(BUTTON3);

    // Button 1 controls LED 1
    if (buttonState1 == LOW)
    {
        digitalWrite(LED1, HIGH);
    }
    else
    {
        digitalWrite(LED1, LOW);
    }

    // Button 2 controls LED 2
    if (buttonState2 == LOW)
    {
        digitalWrite(LED2, HIGH);
    }
    else
    {
        digitalWrite(LED2, LOW);
    }

    // Button 3 controls LED 3
    if (buttonState3 == LOW)
    {
        digitalWrite(LED3, HIGH);
    }
    else
    {
        digitalWrite(LED3, LOW);
    }
}
