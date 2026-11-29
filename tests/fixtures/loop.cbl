      *> LOOP: never terminates. The ghost runner's timeout must kill it.
       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOOP.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-N  PIC 9(9) VALUE 0.
       PROCEDURE DIVISION.
       FOREVER.
           ADD 1 TO WS-N.
           GO TO FOREVER.
