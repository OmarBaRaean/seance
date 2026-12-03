       IDENTIFICATION DIVISION.
       PROGRAM-ID. INVOICE-TOTALS.
      *> Invoice total = quantity x unit price - discount.
      *> Traps: SUBTOTAL overflows silently (left digits dropped),
      *>        TOTAL is unsigned (sign dropped) and has ON SIZE ERROR.
      *> Input (24 chars): INV-ID X(6), QTY 9(4), UNIT-PRICE 9(5)V99,
      *>                   DISCOUNT 9(5)V99
      *> Output: INV-ID SUBTOTAL TOTAL   (or INV-ID OVERFLOW)
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  IN-RECORD.
           05  IN-INV-ID        PIC X(6).
           05  IN-QTY           PIC 9(4).
           05  IN-PRICE         PIC 9(5)V99.
           05  IN-DISCOUNT      PIC 9(5)V99.
       01  WS-SUBTOTAL          PIC 9(7)V99.
       01  WS-TOTAL             PIC 9(6)V99.
       01  OUT-LINE.
           05  OUT-INV-ID       PIC X(6).
           05  FILLER           PIC X VALUE SPACE.
           05  OUT-SUBTOTAL     PIC 9(7).99.
           05  FILLER           PIC X VALUE SPACE.
           05  OUT-TOTAL        PIC 9(6).99.
       01  ERR-LINE.
           05  ERR-INV-ID       PIC X(6).
           05  FILLER           PIC X(9) VALUE " OVERFLOW".
       PROCEDURE DIVISION.
           ACCEPT IN-RECORD
           COMPUTE WS-SUBTOTAL = IN-QTY * IN-PRICE
           COMPUTE WS-TOTAL = WS-SUBTOTAL - IN-DISCOUNT
               ON SIZE ERROR
                   MOVE IN-INV-ID TO ERR-INV-ID
                   DISPLAY ERR-LINE
                   STOP RUN
           END-COMPUTE
           MOVE IN-INV-ID   TO OUT-INV-ID
           MOVE WS-SUBTOTAL TO OUT-SUBTOTAL
           MOVE WS-TOTAL    TO OUT-TOTAL
           DISPLAY OUT-LINE
           STOP RUN.
