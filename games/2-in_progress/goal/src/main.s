; Goal! (Atari ST -> Atari Jaguar) - Phase 1 (Tom GPU p2c + Line-A + InitVideo)
; Memory Map:
;   $000000..$0003FF : 68000 vectors
;   $000456          : _vblqueue ptr -> $005100
;   $005000..$0053FF : Hardware shadows, TOS shim state, Line-A vars, open files
;   $006000..$0061FF : OP list template ($6000) and active OP list ($6100)
;   $080000..$087FFF : Default ST 4bpp planar framebuffer (32,000 bytes)
;   $090000..$097FFF : Jaguar 4bpp chunky framebuffer (32,000 bytes)
;   $0C3F00          : Initial 68000 stack pointer
;   $0C4000..$0F2487 : PROG (TEXT + DATA + BSS), A5 = $0ED604
;   $0F2500..$1FFFFF : Malloc heap

	.68000

; --- Jaguar Hardware Registers ---
INT1		equ	$F000E0
INT2		equ	$F000E2
OLP		equ	$F00020
VMODE		equ	$F00028
BORD1		equ	$F0002A
BORD2		equ	$F0002C
HDB1		equ	$F00038
HDB2		equ	$F0003A
HDE		equ	$F0003C
VDB		equ	$F00046
VDE		equ	$F00048
VI		equ	$F0004E
BG		equ	$F00058
CLUT		equ	$F00400

G_PC		equ	$F02110
G_CTRL		equ	$F02114
A1_BASE		equ	$F02200
A1_FLAGS	equ	$F02204
A1_CLIP		equ	$F02208
A1_PIXEL	equ	$F0220C
A1_STEP		equ	$F02210
A1_FSTEP	equ	$F02214
A2_BASE		equ	$F02224
A2_FLAGS	equ	$F02228
A2_MASK		equ	$F0222C
A2_PIXEL	equ	$F02230
A2_STEP		equ	$F02234
B_CMD		equ	$F02238
B_COUNT		equ	$F0223C

JOYSTICK	equ	$F14000
JOYBUTS		equ	$F14002
CONFIG		equ	$F14002

; --- Video Constants (Atari Workshop InitVideo) ---
NTSC_HMID	equ	823
NTSC_WIDTH	equ	1400
NTSC_VMID	equ	266
NTSC_HEIGHT	equ	241
PAL_HMID	equ	843
PAL_WIDTH	equ	1380
PAL_VMID	equ	322
PAL_HEIGHT	equ	287

; --- Fixed RAM Locations ---
ST_PAL_SHADOW	equ	$005000		; 16 words ($5000..$501F)
MFP_TBDR_SHAD	equ	$005040
MFP_TBCR_SHAD	equ	$005042
MFP_TADR_SHAD	equ	$005044
MFP_TACR_SHAD	equ	$005046
MFP_IRQ_SHAD	equ	$005048
YM_SEL_SHAD	equ	$005060
YM_DAT_SHAD	equ	$005062

VBL_COUNT	equ	$005070		; long
ST_PHYSBASE	equ	$005074		; long
ST_LOGBASE	equ	$005078		; long
HEAP_PTR	equ	$00507C		; long
DTA_PTR		equ	$005080		; long
FS_IDX		equ	$005090		; long
FS_PAT		equ	$005094		; 16 bytes
KBDVECS		equ	$0050A0		; 36 bytes (joyvec at +$18 = $50B8)
JOY_PKT		equ	$0050C8		; 4 bytes
LAST_TRAP	equ	$0050D0		; long
FOPEN_CNT	equ	$0050D4		; long
FOPEN_RES	equ	$0050D8		; long
GPU_SRC_PTR	equ	$0050E0		; long (read by Tom GPU)
GPU_DST_PTR	equ	$0050E4		; long (read by Tom GPU)
VBL_QUEUE	equ	$005100		; 8 longs
OPEN_FILES	equ	$005200		; 8 handles x 16 bytes
LINEA_VARS	equ	$005300		; 128 bytes Line-A variable struct

OP_TEMPLATE	equ	$006000		; 64 bytes, phrase aligned
OP_ACTIVE	equ	$006100		; 64 bytes, phrase aligned
ST_FB_DEFAULT	equ	$080000
JAG_FB		equ	$090000
PROG_BASE	equ	$0C4000
PROG_TEXT_LEN	equ	136710
PROG_DATA_LEN	equ	21044
PROG_IMG_LEN	equ	(PROG_TEXT_LEN+PROG_DATA_LEN)
PROG_BSS_START	equ	(PROG_BASE+PROG_IMG_LEN)
PROG_BSS_LEN	equ	31822
HEAP_START	equ	$0F2500
HEAP_END	equ	$1FF000

	.text
start:
	move.w	#$2700,sr
	lea	$0C3F00,sp
	move.w	#$FFFF,VI

	; Unmute audio on real hardware (JOYSTICK bit 8 = 1)
	move.w	#$81FE,JOYSTICK

	; Clear Jaguar borders & background
	move.w	#0,BG
	move.w	#0,BORD1
	move.w	#0,BORD2

	; Clear shim state $005000..$0053FF
	lea	$005000,a0
	move.w	#($400/4)-1,d0
.clr_shim:
	move.l	#0,(a0)+
	dbra	d0,.clr_shim

	; Init shim pointers & TOS low-memory vars
	move.l	#ST_FB_DEFAULT,ST_PHYSBASE
	move.l	#ST_FB_DEFAULT,ST_LOGBASE
	move.l	#HEAP_START,HEAP_PTR
	move.l	#VBL_QUEUE,$0456.w
	move.w	#$0003,$0484.w

	; Clear default ST & Jaguar framebuffers
	lea	ST_FB_DEFAULT,a0
	move.w	#(32000/4)-1,d0
.clr_stfb:
	move.l	#0,(a0)+
	dbra	d0,.clr_stfb

	lea	JAG_FB,a0
	move.w	#(32000/4)-1,d0
.clr_jagfb:
	move.l	#0,(a0)+
	dbra	d0,.clr_jagfb

	; Install 68000 exception & TRAP vectors
	move.l	#vec_linea,$0028.w	; Line-A ($A000/$A003/$A005/$A00C/$A00D)
	move.l	#vec_trap1,$0084.w	; TRAP #1 (GEMDOS)
	move.l	#vec_trap4,$0090.w	; TRAP #4
	move.l	#vec_trap13,$00B4.w	; TRAP #13 (BIOS)
	move.l	#vec_trap14,$00B8.w	; TRAP #14 (XBIOS)
	move.l	#vec_vbl,$0100.w	; Jaguar VI interrupt

	; Load Tom GPU p2c binary ($F03000) via Blitter (64-bit phrase transfer, NO BUSHI)
	bsr	load_gpu_p2c

	; Copy PROG (TEXT + DATA) from ROM to $0C4000 and zero BSS
	lea	prog_image_rom,a0
	lea	PROG_BASE,a1
	move.l	#((PROG_IMG_LEN+3)/4)-1,d0
.copy_prog:
	move.l	(a0)+,(a1)+
	dbra	d0,.copy_prog

	lea	PROG_BSS_START,a0
	move.l	#((PROG_BSS_LEN+3)/4)-1,d0
.zero_bss:
	move.l	#0,(a0)+
	dbra	d0,.zero_bss

	; Build OP list & start Jaguar video (Atari InitVideo)
	bsr	init_video

	; Enable interrupts & jump to PROG at $0C4000
	move.w	#$2000,sr
	jmp	PROG_BASE

; ---------------------------------------------------------------------------
; load_gpu_p2c: Blit gpu_p2c_rom -> $F03000 (phrase-aligned, NO BUSHI)
; ---------------------------------------------------------------------------
load_gpu_p2c:
.wait_blit1:
	move.l	B_CMD,d0
	btst	#0,d0
	beq.s	.wait_blit1

	move.l	#0,A1_CLIP
	move.l	#0,A1_PIXEL
	move.l	#0,A2_PIXEL
	move.l	#$FFFFFFFF,A2_MASK
	move.l	#$00000028,A1_FLAGS	; PITCH1 | PIXEL32 | XADDPHR
	move.l	#$00000028,A2_FLAGS
	move.l	#$00F03000,A1_BASE
	move.l	#gpu_p2c_rom,A2_BASE
	move.l	#((gpu_p2c_end-gpu_p2c_rom+7)/8)*2,d0
	or.l	#$00010000,d0		; outer = 1 line, inner = n_longs (PIXEL32)
	move.l	d0,B_COUNT
	move.l	#$01800001,B_CMD	; SRCEN | LFU_S (NO BUSHI)
.wait_blit2:
	move.l	B_CMD,d0
	btst	#0,d0
	beq.s	.wait_blit2
	rts

; ---------------------------------------------------------------------------
; init_video: Official Atari InitVideo + centered 320x200 4bpp OP list
; ---------------------------------------------------------------------------
init_video:
	move.w	CONFIG,d0
	andi.w	#$0010,d0		; bit 4: 0=PAL, 1=NTSC
	beq.s	.pal_vals
	move.w	#NTSC_HMID,d2
	move.w	#NTSC_WIDTH,d0
	move.w	#NTSC_VMID,d6
	move.w	#NTSC_HEIGHT,d4
	bra.s	.calc_vals
.pal_vals:
	move.w	#PAL_HMID,d2
	move.w	#PAL_WIDTH,d0
	move.w	#PAL_VMID,d6
	move.w	#PAL_HEIGHT,d4
.calc_vals:
	move.w	d0,d1
	asr.w	#1,d1			; width / 2
	sub.w	d1,d2
	addq.w	#4,d2			; a_hdb = (hmid - width/2) + 4
	subq.w	#1,d1
	ori.w	#$0400,d1		; a_hde = (width/2 - 1) | $400
	move.w	d1,HDE
	move.w	d2,HDB1
	move.w	d2,HDB2

	move.w	d6,d5
	sub.w	d4,d5			; a_vdb = vmid - height
	add.w	d4,d6			; a_vde = vmid + height
	move.w	d5,VDB
	move.w	#$FFFF,VDE		; REQUIRED!

	; Build OP list centered vertically at ypos = a_vdb + 40
	; d5 = a_vdb
	move.w	d5,d4
	add.w	#40,d4			; ypos_start (half-lines)
	move.w	d4,d3
	add.w	#400,d3			; ypos_end = ypos_start + 400

	lea	OP_TEMPLATE,a0

	; Object 0 ($6000): BRANCH if VC < ypos_start -> STOP at $6030
	move.l	#($0C06>>8),d0
	move.w	d4,d1
	lsl.w	#3,d1
	swap	d1
	clr.w	d1
	swap	d1
	or.l	#((($0C06&$FF)<<24)|$4000|3),d1
	move.l	d0,(a0)+
	move.l	d1,(a0)+

	; Object 1 ($6008): BRANCH if VC > ypos_end -> STOP at $6030
	move.l	#($0C06>>8),d0
	move.w	d3,d1
	lsl.w	#3,d1
	swap	d1
	clr.w	d1
	swap	d1
	or.l	#((($0C06&$FF)<<24)|$8000|3),d1
	move.l	d0,(a0)+
	move.l	d1,(a0)+

	; Object 2 ($6010): BITMAP (320x200, 4bpp CLUT at $090000, XPOS=15, LINK=$6030)
	move.l	#(($12000<<11)|($0C06>>8)),d0
	move.w	d4,d1
	lsl.w	#3,d1
	swap	d1
	clr.w	d1
	swap	d1
	or.l	#((($0C06&$FF)<<24)|(200<<14)|0),d1
	move.l	#(20>>4),d2
	move.l	#(((20&$0F)<<28)|(20<<18)|(1<<15)|(2<<12)|15),d3
	move.l	d0,(a0)+
	move.l	d1,(a0)+
	move.l	d2,(a0)+
	move.l	d3,(a0)+

	; Padding & STOP at $6030
	move.l	#0,(a0)+
	move.l	#4,(a0)+
	move.l	#0,(a0)+
	move.l	#4,(a0)+
	move.l	#0,(a0)+
	move.l	#4,(a0)+

	bsr	copy_op_list

	move.l	#OP_ACTIVE,d0
	swap	d0
	move.l	d0,OLP

	move.w	d6,d0
	ori.w	#1,d0			; odd VI line
	move.w	d0,VI
	move.w	#$06C7,VMODE		; VIDEN | RGB16 | CSYNC | BGEN | PWIDTH4
	move.w	#$0001,INT1		; Enable VI interrupt
	rts

copy_op_list:
	lea	OP_TEMPLATE,a0
	lea	OP_ACTIVE,a1
	moveq	#(64/4)-1,d0
.cp_op:
	move.l	(a0)+,(a1)+
	dbra	d0,.cp_op
	rts

; ---------------------------------------------------------------------------
; Jaguar VBL Interrupt ($0100) - fast! Tom GPU handles 4bpp p2c
; ---------------------------------------------------------------------------
vec_vbl:
	movem.l	d0-d7/a0-a6,-(sp)

	bsr	copy_op_list
	move.l	#OP_ACTIVE,d0
	swap	d0
	move.l	d0,OLP

	move.w	#$0101,INT1
	move.w	#0,INT2

	addq.l	#1,VBL_COUNT

	; Update 16-entry CLUT from ST_PAL_SHADOW
	bsr	update_clut

	; Trigger Tom GPU p2c if idle (G_CTRL bit 0 == 0)
	move.l	G_CTRL,d0
	btst	#0,d0
	bne.s	.gpu_busy
	move.l	ST_PHYSBASE,GPU_SRC_PTR
	move.l	#JAG_FB,GPU_DST_PTR
	move.l	#$00F03000,G_PC
	move.l	#1,G_CTRL
.gpu_busy:

	; Poll JagPad and feed PROG joyvec if installed
	bsr	poll_jagpad

	; Run any _vblqueue callbacks
	lea	VBL_QUEUE,a0
	moveq	#7,d7
.vblq_loop:
	move.l	(a0)+,d0
	beq.s	.vblq_next
	movem.l	d7/a0,-(sp)
	movea.l	d0,a1
	jsr	(a1)
	movem.l	(sp)+,d7/a0
.vblq_next:
	dbra	d7,.vblq_loop

	movem.l	(sp)+,d0-d7/a0-a6
	rte

; ---------------------------------------------------------------------------
; update_clut: Convert 16 ST $0RGB (3-bit/ch) words -> Jaguar R5B5G6 in CLUT
; ---------------------------------------------------------------------------
update_clut:
	lea	ST_PAL_SHADOW,a0
	lea	CLUT,a1
	moveq	#15,d7
.clut_loop:
	move.w	(a0)+,d0
	move.w	d0,d1
	and.w	#$0700,d1
	lsl.w	#5,d1			; R
	move.w	d0,d2
	and.w	#$0007,d2
	lsl.w	#8,d2			; B
	move.w	d0,d3
	and.w	#$0070,d3
	lsr.w	#1,d3			; G
	or.w	d2,d1
	or.w	d3,d1
	move.w	d1,(a1)+
	dbra	d7,.clut_loop
	rts

; ---------------------------------------------------------------------------
; poll_jagpad: Read Port 0 (keeping bit 8 = 1!) and invoke KBDVECS+$18 joyvec
; ---------------------------------------------------------------------------
poll_jagpad:
	move.l	KBDVECS+$18,d6
	beq	.no_joyvec

	move.w	#$81FE,JOYSTICK
	nop
	nop
	move.w	JOYSTICK,d0
	move.w	JOYBUTS,d1

	moveq	#0,d2			; ST joy byte: bit0=U, 1=D, 2=L, 3=R, 7=Fire
	btst	#8,d0
	bne.s	.not_up
	bset	#0,d2
.not_up:
	btst	#9,d0
	bne.s	.not_down
	bset	#1,d2
.not_down:
	btst	#10,d0
	bne.s	.not_left
	bset	#2,d2
.not_left:
	btst	#11,d0
	bne.s	.not_right
	bset	#3,d2
.not_right:
	btst	#1,d1			; Fire A
	bne.s	.not_fire_a
	bset	#7,d2
.not_fire_a:
	move.w	#$81FD,JOYSTICK
	nop
	nop
	move.w	JOYBUTS,d1
	btst	#1,d1			; Fire B
	bne.s	.not_fire_b
	bset	#7,d2
.not_fire_b:
	move.w	#$81FE,JOYSTICK

	lea	JOY_PKT,a0
	move.b	#$FE,(a0)
	move.b	d2,1(a0)
	move.b	#0,2(a0)
	movea.l	d6,a1
	jsr	(a1)
.no_joyvec:
	rts

; ---------------------------------------------------------------------------
; Line-A ($0028): $A000 Init, $A003 Line, $A005 Filled Rect, $A00C/$A00D Sprite
; ---------------------------------------------------------------------------
vec_linea:
	move.l	a0,-(sp)
	movea.l	6(sp),a0		; PC of $A0xx opcode
	move.w	(a0),d0			; opcode
	addq.l	#2,6(sp)		; advance return PC past $A0xx
	movea.l	(sp)+,a0

	cmp.w	#$A000,d0
	beq.s	.la_init
	cmp.w	#$A005,d0
	beq.s	.la_rect
	cmp.w	#$A003,d0
	beq.w	.la_line
	rte

.la_init:
	move.l	#LINEA_VARS,d0
	movea.l	d0,a0
	rte

; --- $A005: Filled Rectangle in ST_LOGBASE (4bpp interleaved) ---
.la_rect:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	LINEA_VARS,a0
	move.w	$24(a0),d6		; WMODE (0=rep, 1=trans, 2=xor, 3=rev)
	move.w	$26(a0),d0		; X1
	move.w	$28(a0),d1		; Y1
	move.w	$2A(a0),d2		; X2
	move.w	$2C(a0),d3		; Y2

	; Clamp to 0..319, 0..199
	tst.w	d0
	bpl.s	.lr_x1_ok
	moveq	#0,d0
.lr_x1_ok:
	cmp.w	#319,d2
	ble.s	.lr_x2_ok
	move.w	#319,d2
.lr_x2_ok:
	tst.w	d1
	bpl.s	.lr_y1_ok
	moveq	#0,d1
.lr_y1_ok:
	cmp.w	#199,d3
	ble.s	.lr_y2_ok
	move.w	#199,d3
.lr_y2_ok:
	cmp.w	d0,d2
	blt.w	.lr_done
	cmp.w	d1,d3
	blt.w	.lr_done

	; Extract 4-bit color from COLBIT0..3 (+$18, +$1A, +$1C, +$1E)
	moveq	#0,d4
	tst.w	$18(a0)
	beq.s	.lr_cb1
	bset	#0,d4
.lr_cb1:
	tst.w	$1A(a0)
	beq.s	.lr_cb2
	bset	#1,d4
.lr_cb2:
	tst.w	$1C(a0)
	beq.s	.lr_cb3
	bset	#2,d4
.lr_cb3:
	tst.w	$1E(a0)
	beq.s	.lr_cb_done
	bset	#3,d4
.lr_cb_done:

	; Fast path: full-width (X1=0, X2=319) and WMODE=0 (replace)
	tst.w	d6
	bne.s	.lr_general
	tst.w	d0
	bne.s	.lr_general
	cmp.w	#319,d2
	bne.s	.lr_general

	; Build 4 plane fill words (0 or $FFFF) in d5..d7/a4 -> use stack or regs
	; d4 = color bits 0..3; compute row addr = ST_LOGBASE + y*160
	movea.l	ST_LOGBASE,a1
	move.w	d1,d5
	mulu.w	#160,d5
	adda.l	d5,a1
	sub.w	d1,d3			; row_count - 1
	; Build 2 longs for the 4 words: p0|p1 in d5, p2|p3 in d6
	moveq	#0,d5
	btst	#0,d4
	beq.s	.fp_p1
	or.l	#$FFFF0000,d5
.fp_p1:
	btst	#1,d4
	beq.s	.fp_p2
	or.l	#$0000FFFF,d5
.fp_p2:
	moveq	#0,d6
	btst	#2,d4
	beq.s	.fp_p3
	or.l	#$FFFF0000,d6
.fp_p3:
	btst	#3,d4
	beq.s	.fp_row
	or.l	#$0000FFFF,d6
.fp_row:
	moveq	#19,d7			; 20 groups of 16px per row
.fp_col:
	move.l	d5,(a1)+
	move.l	d6,(a1)+
	dbra	d7,.fp_col
	dbra	d3,.fp_row
	bra.s	.lr_done

.lr_general:
	; General per-pixel rectangle fill (d0=x1, d1=y1, d2=x2, d3=y2, d4=col, d6=wmode)
	movea.l	ST_LOGBASE,a1
	move.w	d1,d5
	mulu.w	#160,d5
	adda.l	d5,a1			; row ptr
	sub.w	d1,d3			; y_cnt - 1
.lr_y:
	move.w	d0,d5			; cur x = x1
.lr_x:
	move.w	d5,d7
	lsr.w	#4,d7
	lsl.w	#3,d7			; word-group byte offset = (x>>4)*8
	lea	(a1,d7.w),a2
	move.w	d5,d7
	and.w	#15,d7
	eor.w	#15,d7			; bit = 15 - (x & 15)
	bsr	st_plot_px
	addq.w	#1,d5
	cmp.w	d2,d5
	ble.s	.lr_x
	adda.l	#160,a1
	dbra	d3,.lr_y

.lr_done:
	movem.l	(sp)+,d0-d7/a0-a4
	rte

; --- $A003: Arbitrary Line (Bresenham) in ST_LOGBASE ---
.la_line:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	LINEA_VARS,a0
	move.w	$24(a0),d6		; WMODE
	move.w	$26(a0),d0		; X1
	move.w	$28(a0),d1		; Y1
	move.w	$2A(a0),d2		; X2
	move.w	$2C(a0),d3		; Y2

	moveq	#0,d4
	tst.w	$18(a0)
	beq.s	.ll_cb1
	bset	#0,d4
.ll_cb1:
	tst.w	$1A(a0)
	beq.s	.ll_cb2
	bset	#1,d4
.ll_cb2:
	tst.w	$1C(a0)
	beq.s	.ll_cb3
	bset	#2,d4
.ll_cb3:
	tst.w	$1E(a0)
	beq.s	.ll_cb_done
	bset	#3,d4
.ll_cb_done:

	; Compute dx = abs(x2-x1), sx = +-1, dy = -abs(y2-y1), sy = +-1
	; Use a3=sx, a4=sy, d5=err
	sub.w	d0,d2			; x2 - x1
	bge.s	.ll_dx_pos
	neg.w	d2
	moveq	#-1,d5
	movea.l	d5,a3
	bra.s	.ll_dy
.ll_dx_pos:
	moveq	#1,d5
	movea.l	d5,a3
.ll_dy:
	sub.w	d1,d3			; y2 - y1
	bge.s	.ll_dy_pos
	neg.w	d3
	moveq	#-1,d5
	movea.l	d5,a4
	bra.s	.ll_setup
.ll_dy_pos:
	moveq	#1,d5
	movea.l	d5,a4
.ll_setup:
	; d2 = dx (>=0), d3 = dy (>=0)
	move.w	d2,d5
	sub.w	d3,d5			; err = dx - dy
	movea.l	ST_LOGBASE,a1
	; Loop count = max(dx, dy)
	move.w	d2,d7
	cmp.w	d3,d7
	bge.s	.ll_loop
	move.w	d3,d7
.ll_loop:
	; Plot (d0, d1) if in 0..319, 0..199
	tst.w	d0
	bmi.s	.ll_skip
	cmp.w	#319,d0
	bgt.s	.ll_skip
	tst.w	d1
	bmi.s	.ll_skip
	cmp.w	#199,d1
	bgt.s	.ll_skip
	movem.l	d5/d7,-(sp)
	move.w	d1,d5
	mulu.w	#160,d5
	move.w	d0,d7
	lsr.w	#4,d7
	lsl.w	#3,d7
	add.w	d7,d5
	lea	(a1,d5.l),a2
	move.w	d0,d7
	and.w	#15,d7
	eor.w	#15,d7
	bsr.s	st_plot_px
	movem.l	(sp)+,d5/d7
.ll_skip:
	move.w	d7,-(sp)		; save loop counter
	move.w	d5,d7
	add.w	d7,d7			; e2 = 2 * err
	neg.w	d3			; -dy
	cmp.w	d3,d7			; if e2 >= -dy
	blt.s	.ll_chk_y
	add.w	d3,d5			; err -= dy
	add.w	a3,d0			; x += sx
.ll_chk_y:
	neg.w	d3			; restore +dy
	cmp.w	d2,d7			; if e2 <= dx
	bgt.s	.ll_next
	add.w	d2,d5			; err += dx
	add.w	a4,d1			; y += sy
.ll_next:
	move.w	(sp)+,d7
	dbra	d7,.ll_loop
	movem.l	(sp)+,d0-d7/a0-a4
	rte

; Clean Bresenham step without clobbering d1 (replaced .ll_loop above)
; Let's put st_plot_px helper:
; Input: a2 = 8-byte plane group ptr, d7 = bit (0..15), d4 = color (0..15), d6 = WMODE (0..3)
; Preserves: d0-d7, a0-a4
st_plot_px:
	move.l	d0,-(sp)
	moveq	#1,d0
	lsl.w	d7,d0			; mask = 1 << bit
	cmp.w	#2,d6			; WMODE == 2 (XOR)
	beq.s	.px_xor
	; WMODE 0 (replace): set or clear each of 4 planes
	btst	#0,d4
	beq.s	.px_c0
	or.w	d0,(a2)
	bra.s	.px_p1
.px_c0:
	not.w	d0
	and.w	d0,(a2)
	not.w	d0
.px_p1:
	btst	#1,d4
	beq.s	.px_c1
	or.w	d0,2(a2)
	bra.s	.px_p2
.px_c1:
	not.w	d0
	and.w	d0,2(a2)
	not.w	d0
.px_p2:
	btst	#2,d4
	beq.s	.px_c2
	or.w	d0,4(a2)
	bra.s	.px_p3
.px_c2:
	not.w	d0
	and.w	d0,4(a2)
	not.w	d0
.px_p3:
	btst	#3,d4
	beq.s	.px_c3
	or.w	d0,6(a2)
	move.l	(sp)+,d0
	rts
.px_c3:
	not.w	d0
	and.w	d0,6(a2)
	move.l	(sp)+,d0
	rts
.px_xor:
	btst	#0,d4
	beq.s	.px_x1
	eor.w	d0,(a2)
.px_x1:
	btst	#1,d4
	beq.s	.px_x2
	eor.w	d0,2(a2)
.px_x2:
	btst	#2,d4
	beq.s	.px_x3
	eor.w	d0,4(a2)
.px_x3:
	btst	#3,d4
	beq.s	.px_xd
	eor.w	d0,6(a2)
.px_xd:
	move.l	(sp)+,d0
	rts

; ---------------------------------------------------------------------------
; TRAP #4 ($0090) & TRAP #13 ($00B4)
; ---------------------------------------------------------------------------
vec_trap4:
	rte

vec_trap13:
	moveq	#0,d0
	rte

; ---------------------------------------------------------------------------
; TRAP #1 (GEMDOS)
; ---------------------------------------------------------------------------
vec_trap1:
	move.w	6(sp),d0
	move.l	#$00010000,d1
	move.w	d0,d1
	move.l	d1,LAST_TRAP

	cmp.w	#$00,d0			; Pterm0
	beq.w	.gem_pterm
	cmp.w	#$0E,d0			; Dsetdrv
	beq.w	.gem_dsetdrv
	cmp.w	#$1A,d0			; Fsetdta
	beq.w	.gem_fsetdta
	cmp.w	#$20,d0			; Super
	beq.w	.gem_zero
	cmp.w	#$36,d0			; Dfree
	beq.w	.gem_dfree
	cmp.w	#$3C,d0			; Fcreate
	beq.w	.gem_neg1
	cmp.w	#$3D,d0			; Fopen
	beq.w	.gem_fopen
	cmp.w	#$3E,d0			; Fclose
	beq.w	.gem_fclose
	cmp.w	#$3F,d0			; Fread
	beq.w	.gem_fread
	cmp.w	#$40,d0			; Fwrite
	beq.w	.gem_fwrite
	cmp.w	#$41,d0			; Fdelete
	beq.w	.gem_zero
	cmp.w	#$42,d0			; Fseek
	beq.w	.gem_fseek
	cmp.w	#$48,d0			; Malloc
	beq.w	.gem_malloc
	cmp.w	#$49,d0			; Mfree
	beq.w	.gem_zero
	cmp.w	#$4E,d0			; Fsfirst
	beq.w	.gem_fsfirst
	cmp.w	#$4F,d0			; Fsnext
	beq.w	.gem_fsnext
.gem_zero:
	moveq	#0,d0
	rte
.gem_neg1:
	moveq	#-1,d0
	rte
.gem_pterm:
	bra.s	.gem_pterm
.gem_dsetdrv:
	moveq	#1,d0
	rte
.gem_fsetdta:
	move.l	8(sp),DTA_PTR
	moveq	#0,d0
	rte
.gem_dfree:
	movea.l	8(sp),a0
	move.l	#$0400,(a0)+
	move.l	#$0800,(a0)+
	move.l	#$0200,(a0)+
	move.l	#$0002,(a0)+
	moveq	#0,d0
	rte

.gem_fopen:
	movem.l	d1-d3/a0-a3,-(sp)
	movea.l	(7*4)+8(sp),a0
	bsr	romfs_find
	tst.l	d0
	bmi.s	.fopen_fail
	movea.l	d0,a1
	lea	OPEN_FILES,a2
	moveq	#1,d1
.fopen_slot:
	tst.l	12(a2)
	beq.s	.fopen_alloc
	adda.l	#16,a2
	addq.w	#1,d1
	cmp.w	#9,d1
	blt.s	.fopen_slot
	moveq	#-35,d0
	bra.s	.fopen_done
.fopen_alloc:
	lea	romfs_rom,a3
	adda.l	16(a1),a3
	move.l	a3,(a2)
	move.l	20(a1),4(a2)
	move.l	#0,8(a2)
	move.l	#1,12(a2)
	move.l	d1,d0
	bra.s	.fopen_done
.fopen_fail:
	moveq	#-33,d0
.fopen_done:
	addq.l	#1,FOPEN_CNT
	move.l	d0,FOPEN_RES
	movem.l	(sp)+,d1-d3/a0-a3
	rte

.gem_fclose:
	move.w	8(sp),d0
	cmp.w	#1,d0
	blt.s	.fclose_err
	cmp.w	#8,d0
	bgt.s	.fclose_err
	subq.w	#1,d0
	lsl.w	#4,d0
	lea	OPEN_FILES,a0
	move.l	#0,12(a0,d0.w)
	moveq	#0,d0
	rte
.fclose_err:
	moveq	#-37,d0
	rte

.gem_fread:
	movem.l	d1-d3/a0-a2,-(sp)
	move.w	(6*4)+8(sp),d0
	move.l	(6*4)+10(sp),d1
	movea.l	(6*4)+14(sp),a1
	cmp.w	#1,d0
	blt.s	.fread_err
	cmp.w	#8,d0
	bgt.s	.fread_err
	subq.w	#1,d0
	lsl.w	#4,d0
	lea	OPEN_FILES,a0
	adda.w	d0,a0
	tst.l	12(a0)
	beq.s	.fread_err
	move.l	4(a0),d2
	sub.l	8(a0),d2
	ble.s	.fread_eof
	cmp.l	d2,d1
	ble.s	.fread_ok_len
	move.l	d2,d1
.fread_ok_len:
	movea.l	(a0),a2
	adda.l	8(a0),a2
	add.l	d1,8(a0)
	move.l	d1,d0
	bra.s	.fread_copy_chk
.fread_copy:
	move.b	(a2)+,(a1)+
.fread_copy_chk:
	subq.l	#1,d1
	bpl.s	.fread_copy
	bra.s	.fread_done
.fread_eof:
	moveq	#0,d0
	bra.s	.fread_done
.fread_err:
	moveq	#-37,d0
.fread_done:
	movem.l	(sp)+,d1-d3/a0-a2
	rte

.gem_fwrite:
	move.l	10(sp),d0
	rte

.gem_fseek:
	movem.l	d1-d2/a0,-(sp)
	move.l	(3*4)+8(sp),d1
	move.w	(3*4)+12(sp),d0
	move.w	(3*4)+14(sp),d2
	cmp.w	#1,d0
	blt.s	.fseek_err
	cmp.w	#8,d0
	bgt.s	.fseek_err
	subq.w	#1,d0
	lsl.w	#4,d0
	lea	OPEN_FILES,a0
	adda.w	d0,a0
	tst.l	12(a0)
	beq.s	.fseek_err
	cmp.w	#0,d2
	beq.s	.fseek_set
	cmp.w	#1,d2
	beq.s	.fseek_cur
	move.l	4(a0),d0
	add.l	d1,d0
	bra.s	.fseek_clamp
.fseek_set:
	move.l	d1,d0
	bra.s	.fseek_clamp
.fseek_cur:
	move.l	8(a0),d0
	add.l	d1,d0
.fseek_clamp:
	tst.l	d0
	bpl.s	.fseek_hi
	moveq	#0,d0
.fseek_hi:
	cmp.l	4(a0),d0
	ble.s	.fseek_store
	move.l	4(a0),d0
.fseek_store:
	move.l	d0,8(a0)
	bra.s	.fseek_done
.fseek_err:
	moveq	#-37,d0
.fseek_done:
	movem.l	(sp)+,d1-d2/a0
	rte

.gem_malloc:
	move.l	8(sp),d0
	cmp.l	#-1,d0
	bne.s	.malloc_alloc
	move.l	#HEAP_END,d0
	sub.l	HEAP_PTR,d0
	rte
.malloc_alloc:
	addq.l	#3,d0
	andi.l	#$FFFFFFFC,d0
	move.l	HEAP_PTR,d1
	move.l	d1,a0
	add.l	d0,d1
	cmp.l	#HEAP_END,d1
	bgt.s	.malloc_fail
	move.l	d1,HEAP_PTR
	move.l	a0,d0
	rte
.malloc_fail:
	moveq	#0,d0
	rte

.gem_fsfirst:
	movem.l	d1-d4/a0-a3,-(sp)
	movea.l	(8*4)+8(sp),a0
	tst.b	(a0)
	beq.s	.fs_fail
	cmp.b	#':',1(a0)
	bne.s	.fs_chk_sl
	addq.l	#2,a0
.fs_chk_sl:
	cmp.b	#$5C,(a0)
	bne.s	.fs_cp_pat
	addq.l	#1,a0
.fs_cp_pat:
	lea	FS_PAT,a1
	moveq	#14,d1
.fs_pat_loop:
	move.b	(a0)+,d0
	cmp.b	#'a',d0
	blt.s	.fs_pat_up
	cmp.b	#'z',d0
	bgt.s	.fs_pat_up
	sub.b	#$20,d0
.fs_pat_up:
	move.b	d0,(a1)+
	beq.s	.fs_pat_done
	dbra	d1,.fs_pat_loop
	move.b	#0,(a1)
.fs_pat_done:
	move.l	#0,FS_IDX
	bsr	fs_scan_next
	movem.l	(sp)+,d1-d4/a0-a3
	rte
.fs_fail:
	moveq	#-33,d0
	movem.l	(sp)+,d1-d4/a0-a3
	rte

.gem_fsnext:
	movem.l	d1-d4/a0-a3,-(sp)
	bsr	fs_scan_next
	movem.l	(sp)+,d1-d4/a0-a3
	rte

fs_scan_next:
	lea	romfs_rom,a1
	move.l	(a1)+,d3
	move.l	FS_IDX,d2
.fsn_loop:
	cmp.l	d3,d2
	bge.s	.fsn_none
	move.l	d2,d0
	lsl.l	#5,d0
	lea	(a1,d0.l),a2
	addq.l	#1,d2
	lea	FS_PAT,a0
	movea.l	a2,a3
	bsr	tos_fnmatch
	tst.l	d0
	bne.s	.fsn_loop
	move.l	d2,FS_IDX
	movea.l	DTA_PTR,a0
	move.b	#0,21(a0)
	move.l	20(a2),26(a0)
	lea	30(a0),a0
	moveq	#13,d1
.fsn_cp:
	move.b	(a2)+,(a0)+
	dbra	d1,.fsn_cp
	moveq	#0,d0
	rts
.fsn_none:
	move.l	d2,FS_IDX
	moveq	#-49,d0
	rts

tos_fnmatch:
	movem.l	d1-d2/a0/a3,-(sp)
.tfm_loop:
	move.b	(a0)+,d0
	beq.s	.tfm_pat_end
	cmp.b	#'*',d0
	beq.s	.tfm_star
	cmp.b	#'?',d0
	beq.s	.tfm_qmark
	move.b	(a3)+,d1
	cmp.b	d0,d1
	bne.s	.tfm_no
	bra.s	.tfm_loop
.tfm_qmark:
	tst.b	(a3)+
	beq.s	.tfm_no
	bra.s	.tfm_loop
.tfm_star:
	move.b	(a0),d0
	beq.s	.tfm_yes
	cmp.b	#'.',d0
	bne.s	.tfm_no
	addq.l	#1,a0
.tfm_find_dot:
	move.b	(a3)+,d1
	beq.s	.tfm_no_dot
	cmp.b	#'.',d1
	bne.s	.tfm_find_dot
	bra.s	.tfm_loop
.tfm_no_dot:
	cmp.b	#'*',(a0)
	beq.s	.tfm_yes
	bra.s	.tfm_no
.tfm_pat_end:
	tst.b	(a3)
	bne.s	.tfm_no
.tfm_yes:
	moveq	#0,d0
	movem.l	(sp)+,d1-d2/a0/a3
	rts
.tfm_no:
	moveq	#-1,d0
	movem.l	(sp)+,d1-d2/a0/a3
	rts

romfs_find:
	movem.l	d1-d4/a0-a3,-(sp)
	tst.b	(a0)
	beq.s	.rf_fail
	cmp.b	#':',1(a0)
	bne.s	.rf_chk_slash
	addq.l	#2,a0
.rf_chk_slash:
	cmp.b	#$5C,(a0)
	bne.s	.rf_start
	addq.l	#1,a0
.rf_start:
	lea	romfs_rom,a1
	move.l	(a1)+,d1
	subq.l	#1,d1
.rf_loop:
	movea.l	a0,a2
	movea.l	a1,a3
.rf_cmp:
	move.b	(a2)+,d2
	cmp.b	#'a',d2
	blt.s	.rf_up_ok
	cmp.b	#'z',d2
	bgt.s	.rf_up_ok
	sub.b	#$20,d2
.rf_up_ok:
	move.b	(a3)+,d3
	cmp.b	d2,d3
	bne.s	.rf_next
	tst.b	d2
	beq.s	.rf_found
	bra.s	.rf_cmp
.rf_next:
	adda.l	#32,a1
	dbra	d1,.rf_loop
.rf_fail:
	moveq	#-1,d0
	bra.s	.rf_done
.rf_found:
	move.l	a1,d0
.rf_done:
	movem.l	(sp)+,d1-d4/a0-a3
	rts

; ---------------------------------------------------------------------------
; TRAP #14 (XBIOS)
; ---------------------------------------------------------------------------
vec_trap14:
	move.w	6(sp),d0
	move.l	#$000E0000,d1
	move.w	d0,d1
	move.l	d1,LAST_TRAP

	cmp.w	#$02,d0			; Physbase
	beq.w	.xb_physbase
	cmp.w	#$04,d0			; Getrez
	beq.w	.xb_zero
	cmp.w	#$05,d0			; Setscreen
	beq.w	.xb_setscreen
	cmp.w	#$06,d0			; Setpalette
	beq.w	.xb_setpalette
	cmp.w	#$07,d0			; Setcolor
	beq.w	.xb_setcolor
	cmp.w	#$22,d0			; Kbdvbase
	beq.w	.xb_kbdvbase
	cmp.w	#$25,d0			; Vsync
	beq.w	.xb_vsync
	cmp.w	#$26,d0			; Supexec
	beq.w	.xb_supexec
.xb_zero:
	moveq	#0,d0
	rte

.xb_physbase:
	move.l	ST_PHYSBASE,d0
	rte

.xb_setscreen:
	move.l	8(sp),d0
	cmp.l	#-1,d0
	beq.s	.ss_phys
	move.l	d0,ST_LOGBASE
.ss_phys:
	move.l	12(sp),d0
	cmp.l	#-1,d0
	beq.s	.ss_done
	move.l	d0,ST_PHYSBASE
.ss_done:
	moveq	#0,d0
	rte

.xb_setpalette:
	movea.l	8(sp),a0
	lea	ST_PAL_SHADOW,a1
	moveq	#15,d0
.sp_loop:
	move.w	(a0)+,(a1)+
	dbra	d0,.sp_loop
	moveq	#0,d0
	rte

.xb_setcolor:
	move.w	8(sp),d0
	and.w	#15,d0
	add.w	d0,d0
	lea	ST_PAL_SHADOW,a0
	move.w	(a0,d0.w),d1
	move.w	10(sp),d2
	bmi.s	.sc_done
	move.w	d2,(a0,d0.w)
.sc_done:
	move.w	d1,d0
	ext.l	d0
	rte

.xb_kbdvbase:
	move.l	#KBDVECS,d0
	rte

.xb_vsync:
	move.l	VBL_COUNT,d0
.vs_wait:
	cmp.l	VBL_COUNT,d0
	beq.s	.vs_wait
	moveq	#0,d0
	rte

.xb_supexec:
	movea.l	8(sp),a0
	jsr	(a0)
	rte

	.data
	.phrase
gpu_p2c_rom:
	.incbin	"work/gpu_p2c.bin"
gpu_p2c_end:
	.phrase
prog_image_rom:
	.incbin	"work/prog_image.bin"
	.phrase
romfs_rom:
	.incbin	"work/romfs.bin"
