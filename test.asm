; This is a test program for the assembler
; Nobody knows what will happen but it should be spectacular to watch

LXI H, 0x8100

XRA A
MVI B, 0        ;; the first variable to be used for fibo
MVI C, 1        ;; the second variable that is to be used for fibo
MVI D, 10        ;; counter variable that can be used to do stuff idk

loop:
    MOV A, B    ;; A = B + C   
    ADD C
    NOP

    MOV B, C    ;; B = C
    MOV C, A    ;; C = A
    NOP

    MOV M, B    ;; MEM[HL] = A
    INX H       ;; HL ++ 

    DCR D       ;; D--
    JNZ loop    ;; if D is not zero goto loop

HLT
