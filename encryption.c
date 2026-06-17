#include <reg51.h>
#include <string.h>

// LCD Pin Definitions
#define LCD_DATA P2           // LCD Data port (D0-D7 connected to P2)
sbit RS = P3^5;              // Register Select -> P3.5
sbit RW = P3^6;              // Read/Write -> P3.6
sbit EN = P3^7;              // Enable -> P3.7

// Keypad Pin Definitions (4 Rows, 3 Columns)
sbit R1 = P1^0;              // Row 1 -> P1.0
sbit R2 = P1^1;              // Row 2 -> P1.1
sbit R3 = P1^2;              // Row 3 -> P1.2
sbit R4 = P1^3;              // Row 4 -> P1.3
sbit C1 = P1^4;              // Column 1 -> P1.4
sbit C2 = P1^5;              // Column 2 -> P1.5
sbit C3 = P1^6;              // Column 3 -> P1.6

// Keypad mapping (4x3)
unsigned char keys[4][3] = {
    {'1','2','3'},
    {'4','5','6'},
    {'7','8','9'},
    {'*','0','#'}
};

// Global variables
unsigned char entered_number[17];  // Store entered digits (max 16)
unsigned char digit_count = 0;

// Function declarations
void delay_ms(unsigned int ms);
void lcd_cmd(unsigned char cmd);
void lcd_data(unsigned char dat);
void lcd_init(void);
void lcd_string(unsigned char *str);
void lcd_clear(void);
void lcd_gotoxy(unsigned char row, unsigned char col);
unsigned char get_key(void);
void display_number(void);

// Delay function
void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for(i = 0; i < ms; i++)
        for(j = 0; j < 127; j++);
}

// LCD command
void lcd_cmd(unsigned char cmd) {
    LCD_DATA = cmd;
    RS = 0;
    RW = 0;
    EN = 1;
    delay_ms(2);
    EN = 0;
}

// LCD data
void lcd_data(unsigned char dat) {
    LCD_DATA = dat;
    RS = 1;
    RW = 0;
    EN = 1;
    delay_ms(2);
    EN = 0;
}

// LCD string
void lcd_string(unsigned char *str) {
    while(*str) {
        lcd_data(*str++);
    }
}

// LCD clear
void lcd_clear(void) {
    lcd_cmd(0x01);
    delay_ms(2);
}

// LCD init
void lcd_init(void) {
    delay_ms(20);
    lcd_cmd(0x38);    // 8-bit, 2 lines, 5x7 dots
    delay_ms(5);
    lcd_cmd(0x0C);    // Display ON, Cursor OFF
    delay_ms(2);
    lcd_cmd(0x01);    // Clear display
    delay_ms(2);
    lcd_cmd(0x80);    // Move cursor to line 1, position 0
    delay_ms(2);
}

// LCD goto position
void lcd_gotoxy(unsigned char row, unsigned char col) {
    if(row == 0)
        lcd_cmd(0x80 + col);
    else
        lcd_cmd(0xC0 + col);
    delay_ms(2);
}

// Get key press from 4x3 keypad
unsigned char get_key(void) {
    unsigned char col;
    
    // Check each column
    for(col = 0; col < 3; col++) {
        // Set all columns high initially
        C1 = 1; C2 = 1; C3 = 1;
        
        // Set current column low
        switch(col) {
            case 0: C1 = 0; break;
            case 1: C2 = 0; break;
            case 2: C3 = 0; break;
        }
        
        delay_ms(5);  // Small delay for stabilization
        
        // Check each row
        if(R1 == 0) {
            delay_ms(20);  // Debounce
            while(R1 == 0); // Wait for release
            return keys[0][col];
        }
        if(R2 == 0) {
            delay_ms(20);
            while(R2 == 0);
            return keys[1][col];
        }
        if(R3 == 0) {
            delay_ms(20);
            while(R3 == 0);
            return keys[2][col];
        }
        if(R4 == 0) {
            delay_ms(20);
            while(R4 == 0);
            return keys[3][col];
        }
    }
    
    return 0;  // No key pressed
}

// Display entered number on LCD
void display_number(void) {
    unsigned char i;
    
    lcd_gotoxy(1, 1);  // Start after '>'
    
    // Clear the line first
    for(i = 0; i < 16; i++) {
        lcd_data(' ');
    }
    
    lcd_gotoxy(1, 1);
    
    for(i = 0; i < digit_count; i++) {
        lcd_data(entered_number[i]);
    }
}

// Main function
void main(void) {
    unsigned char key;
    
    lcd_init();
    
    // Display header
    lcd_gotoxy(0, 0);
    lcd_string("Enter Number:");
    lcd_gotoxy(1, 0);
    lcd_data('>');
    
    while(1) {
        key = get_key();
        
        if(key != 0) {
            // If it's a number (0-9)
            if(key >= '0' && key <= '9' && digit_count < 16) {
                entered_number[digit_count] = key;
                digit_count++;
                display_number();
            }
            
            // If '*' is pressed, clear all
            else if(key == '*') {
                digit_count = 0;
                entered_number[0] = '\0';
                lcd_gotoxy(1, 1);
                lcd_string("                ");  // Clear line
                lcd_gotoxy(1, 0);
                lcd_data('>');
            }
            
            // If '#' is pressed, show on top line
            else if(key == '#') {
                unsigned char i;
                lcd_gotoxy(0, 0);
                lcd_string("Number:         ");
                lcd_gotoxy(0, 8);
                for(i = 0; i < digit_count; i++) {
                    lcd_data(entered_number[i]);
                }
                delay_ms(1000);
                lcd_gotoxy(0, 0);
                lcd_string("Enter Number:");
                lcd_gotoxy(1, 0);
                lcd_data('>');
                display_number();
            }
            
            delay_ms(300);  // Prevent multiple reads
        }
    }
}