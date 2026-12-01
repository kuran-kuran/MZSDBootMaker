; Export of the loader embedded in MZSDBootMaker.py.

; Filename terminator revised to 0Dh,00h; field remains 33 bytes.

; The application patches the 33-byte H_NAME field and MZT header name.

; JIKENBOOT - MZ-2200 + MZ2000_SD, Z80AS 0.12

; Build: z80as -x -mJIKENBOOT JIKENBOOT.asm

; JIKEN.mzt: size=F001h..FFFFh, load=0000h, exec=1300h (RAM[0000h] is JP 1300h).

; Header offset 18h supplies RAM[FFFFh]. No TS-1000 calls.

; Only SD commands 93h and 94h. Error: DI/HALT, A=status

; (FEh = incompatible header). Hardware handshake has no timeout.

; SD nibble/byte handshake matches the supplied TS-1000_(SD).mzt.

; MZ-2200 E8: bit7=1,bit6=1 maps text VRAM at D000h.

; D400: tail, D7FE: stack, D7FF: last byte.

; E8 bits 7:6=11 maps text only; E000-FFFF stays normal RAM.

        ORG 012A0H

START:  DI

        IN A,(0E8H)

        AND 01FH

        OR 0C0H

        OUT (0E8H),A

        LD HL,HIGH_IMAGE+(H_TAIL_IMAGE-H_ENTRY)

        LD DE,T_ENTRY

        LD BC,TAIL_SIZE

        LDIR

        IN A,(0E8H)

        AND 03FH

        OUT (0E8H),A

        LD HL,HIGH_IMAGE

        LD DE,0F000H

        LD BC,HIGH_SIZE

        LDIR

        JP H_ENTRY



; Stored immediately after the entry stub, with no padding.

HIGH_IMAGE:

        ORG 0F000H

H_ENTRY: LD SP,0FFF0H

        LD A,08AH

        OUT (0A3H),A

        XOR A

        OUT (0A0H),A

        OUT (0A2H),A

        LD A,093H

        CALL H_SEND

        CALL H_STATUS

        LD HL,H_NAME

        LD B,33

H_NAMES: LD A,(HL)

        CALL H_SEND

        INC HL

        DJNZ H_NAMES

        CALL H_STATUS

        CALL H_STATUS

        LD HL,H_HEADER

        LD BC,128

H_HEAD:  CALL H_RECV

        LD (HL),A

        INC HL

        DEC BC

        LD A,B

        OR C

        JR NZ,H_HEAD

        CALL H_STATUS

        ; Accept F001h..FFFFh; low-memory-only files remain unsupported.

        LD HL,(H_HEADER+012H)

        LD A,H

        CP 0F0H

        JR C,H_BAD_HEADER

        JR NZ,H_SIZE_OK

        LD A,L

        OR A

        JR Z,H_BAD_HEADER

H_SIZE_OK:

        LD HL,(H_HEADER+014H)

        LD A,H

        OR L

        JR NZ,H_BAD_HEADER

        ; Deliberately boot from 0000h; this JIKEN image jumps to 1300h.

        ; Header execution address is not required to be zero.

        ; VRAM tail was installed at startup. Keep it hidden during load.

        LD BC,0F000H

        LD HL,00000H

        CALL H_READ

        ; Text-only mapping leaves high RAM and its stack accessible.

        IN A,(0E8H)

        AND 01FH

        OR 0C0H

        OUT (0E8H),A

        LD A,(H_HEADER+018H)

        LD (0D7FFH),A

        LD HL,(H_HEADER+012H)

        LD A,H

        AND 00FH

        LD H,A

        LD (T_COUNT),HL

        JP T_ENTRY

H_BAD_HEADER:

        LD A,0FEH

        JP H_ERROR

; BC=count, HL=destination. Count and destination survive byte I/O.

H_READ:  LD A,094H

        CALL H_SEND

        CALL H_STATUS

        CALL H_STATUS

        CALL H_STATUS

        LD A,C

        CALL H_SEND

        LD A,B

        CALL H_SEND

H_DATA:  CALL H_RECV

        LD (HL),A

        INC HL

        DEC BC

        LD A,B

        OR C

        JR NZ,H_DATA

        CALL H_STATUS

        RET

H_STATUS: CALL H_RECV

        OR A

        RET Z

        JP H_ERROR

H_ERROR: DI

        HALT

        JR H_ERROR

; Host sends high nibble then low nibble; CHK=PC2, FLG=PC7.

H_SEND:  PUSH AF

        RRCA

        RRCA

        RRCA

        RRCA

        AND 00FH

        CALL H_NIBBLE

        POP AF

        PUSH AF

        AND 00FH

        CALL H_NIBBLE

        POP AF

        RET

H_NIBBLE: OUT (0A0H),A

        LD A,005H

        OUT (0A3H),A

        CALL H_WAIT_HIGH

        LD A,004H

        OUT (0A3H),A

        CALL H_WAIT_LOW

        RET

H_RECV:  CALL H_WAIT_HIGH

        IN A,(0A1H)

        PUSH AF

        LD A,005H

        OUT (0A3H),A

        CALL H_WAIT_LOW

        LD A,004H

        OUT (0A3H),A

        POP AF

        RET

H_WAIT_HIGH:

        IN A,(0A2H)

        AND 080H

        JR Z,H_WAIT_HIGH

        RET

H_WAIT_LOW:

        IN A,(0A2H)

        AND 080H

        JR NZ,H_WAIT_LOW

        RET

H_NAME: DB "JIKEN.mzt",00DH,000H
        DS 22,00DH

H_HEADER: DS 128

H_TAIL_IMAGE:

        ORG 0D400H

T_ENTRY: LD SP,0D7FEH

        ; Second 94h continues from file offset F080h.

        LD BC,(T_COUNT)

        LD HL,0F000H

        CALL T_READ

        ; Only FFFFh-sized input uses the custom extra byte at header 18h.

        LD HL,(T_COUNT)

        LD A,H

        CP 00FH

        JR NZ,T_NO_LAST

        LD A,L

        CP 0FFH

        JR NZ,T_NO_LAST

        LD A,(0D7FFH)

        LD (0FFFFH),A

T_NO_LAST:

        ; 8255 bit-set/reset: set E2h bit 1 (normal reset).

        LD A,003H

        OUT (0E3H),A

T_STOP:  JR T_STOP

; BC=count, HL=destination. Count and destination survive byte I/O.

T_READ:  LD A,094H

        CALL T_SEND

        CALL T_STATUS

        CALL T_STATUS

        CALL T_STATUS

        LD A,C

        CALL T_SEND

        LD A,B

        CALL T_SEND

T_DATA:  CALL T_RECV

        LD (HL),A

        INC HL

        DEC BC

        LD A,B

        OR C

        JR NZ,T_DATA

        CALL T_STATUS

        RET

T_STATUS: CALL T_RECV

        OR A

        RET Z

        JP T_ERROR

T_ERROR: DI

        HALT

        JR T_ERROR

; Host sends high nibble then low nibble; CHK=PC2, FLG=PC7.

T_SEND:  PUSH AF

        RRCA

        RRCA

        RRCA

        RRCA

        AND 00FH

        CALL T_NIBBLE

        POP AF

        PUSH AF

        AND 00FH

        CALL T_NIBBLE

        POP AF

        RET

T_NIBBLE: OUT (0A0H),A

        LD A,005H

        OUT (0A3H),A

        CALL T_WAIT_HIGH

        LD A,004H

        OUT (0A3H),A

        CALL T_WAIT_LOW

        RET

T_RECV:  CALL T_WAIT_HIGH

        IN A,(0A1H)

        PUSH AF

        LD A,005H

        OUT (0A3H),A

        CALL T_WAIT_LOW

        LD A,004H

        OUT (0A3H),A

        POP AF

        RET

T_WAIT_HIGH:

        IN A,(0A2H)

        AND 080H

        JR Z,T_WAIT_HIGH

        RET

T_WAIT_LOW:

        IN A,(0A2H)

        AND 080H

        JR NZ,T_WAIT_LOW

        RET

T_COUNT: DW 0

TAIL_END:

TAIL_SIZE EQU TAIL_END-T_ENTRY

HIGH_SIZE EQU H_TAIL_IMAGE-H_ENTRY+TAIL_SIZE

; ORG changes address calculation only; all three blocks are consecutive

; in the MZT payload. END START retains execution address 12A0h.

        END START

