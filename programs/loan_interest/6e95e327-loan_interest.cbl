       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOAN-INTEREST.
      *> Monthly interest on a loan. No ROUNDED, so COBOL truncates.
      *> Input (21 chars): LOAN-ID X(6), PRINCIPAL 9(7)V99,
      *>                   ANNUAL-RATE 9(2)V9(4)  (percent, 05.2500 = 5.25%)
      *> Output: LOAN-ID PRINCIPAL MONTHLY-INTEREST
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  IN-RECORD.
           05  IN-LOAN-ID       PIC X(6).
           05  IN-PRINCIPAL     PIC 9(7)V99.
           05  IN-RATE          PIC 9(2)V9(4).
       01  WS-INTEREST          PIC 9(7)V99.
       01  OUT-LINE.
           05  OUT-LOAN-ID      PIC X(6).
           05  FILLER           PIC X VALUE SPACE.
           05  OUT-PRINCIPAL    PIC 9(7).99.
           05  FILLER           PIC X VALUE SPACE.
           05  OUT-INTEREST     PIC 9(7).99.
       PROCEDURE DIVISION.
           ACCEPT IN-RECORD
           COMPUTE WS-INTEREST = IN-PRINCIPAL * IN-RATE / 1200
           MOVE IN-LOAN-ID   TO OUT-LOAN-ID
           MOVE IN-PRINCIPAL TO OUT-PRINCIPAL
           MOVE WS-INTEREST  TO OUT-INTEREST
           DISPLAY OUT-LINE
           STOP RUN.
