| TAGU J A A I I | I |
|----------------|---|
|----------------|---|

| n *Development |
|----------------|
| e e en ystem y |

ATARI RI Atari Corporation 1196 Borregas Avenue Sunnyvale, CA 94089-1302

The information in this documentation is © 1994 Atari Corporation, All Rights Reserved except where otherwise noted.

## This Document is Confidential Information and the

Property of Atari Corporation

## Getting Started

Introduction To The Atari Jaguar Development System

Contacts At Atari Phone & Fax Numbers, Electronic Mail Addresses, General Mailing/Shipping Address Online Support Who To Contact For What? Setup & Installation If you have problems Installation Configuation Running Your First Program How to Run A Cartridge In A Development System

## Technical Overview

Overview of Jaguar Hardware & Architecture The Jaguar Development System A Sample Debugging Session A Simple Sample Program Jaguar and Memory Jaguar Video & Clock Speeds The Jaguar Blitter The Jaguar Development System ROMulator Jaguar Controller Support

## Jaguar Software Reference Manual

This simply lists the major subsections. See also the more detailed local Table of Contents)

Table of Contents Introduction Jaguar Video and Object Processor Object Processor Performance Memory Map Object Definitions Description of Object Processor|Pixel Path

## Color Mapping

The CRY Color Scheme

## Graphics Processor Subsystem

Memory Map

## Graphics Processor

Programming The Graphics Processor Design Philosophy Pipe-Lining Memory Interface Arithmetic Functions Interrupts Program Flow Control Register File

## Blitter

Programming The Blitter Address Generation Data Path Bus Interface Register Description Address Registers Control Registers Data Registers

Modes of Operation

## Jerry

Frequency Dividers Programmable Timers Interrupts Pulse Width Modulation DACs Synchronous Serial Interface Asynchronous Serial Interface Joystick Interface General Purpose I/O Decodes

## DSP

Programming The DSP Design Philosophy

Pipe-Lining Memory Map Arithmetic Functions Interrupts Program Flow Control Circular Buffer Management Register File

## Appendices

GPU & DSP Instruction Set Writing Fast GPU & DSP Programs Data Organization - Big and Little Endian

## Technical Reference

Jaguar Console Hardware Release Notes General Guidelines for Cartridges Specific Bits in Production Series Consoles Memory Map & Register List System Setup Registers GPU Registers Blitter Registers Jerry Registers Joystick Registers DSP Registers Jaguar Console Peripheral Specifications Video Ports RF And Composite Video Timings Video Connector DSP Port Multi-Console Games Jaguar Network Jaguar Modem Cartridge/Expansion Port

## Controllers And Controller Ports

Signals And Pinouts Register Addressing - Digital Inputs Device Addressing Reading A Jaguar Controller Standard Jaguar Controller Matrix 4 Player Adapter 6D Controller Head-Mounted Trackers Rotary “Tempest" Controller Analog “Stick” and “Driving” Controllers Reading Bank Switching Controllers

## Audio Subsystem

Cartridges & NVRAM

## Hardware Bugs & Warnings

GPU/DSP Bugs & Warnings Blitter Bugs & Warnings Object Processor Bugs & Warnings Miscellaneous Bugs & Warnings

## Jaguar CD-ROM

Jaguar CD-ROM Emulator Setup Step By Step Setup The Jaguar CD-ROM A Bit About CD-ROMs Some Defiitions

Jaguar CD-ROM BIOS Calling The CD-ROM BIOS Function Reference

Jaguar CD-ROM Authoring Tool With Emulator Creating A New Document Opening An Existing Document Description of the Authoring Window Current Item In The Window

Saving A Document Editing A CD-ROM Document Inserting A Session Inserting A Track Inserting A File Editing A Filename Adding Comments Cut/Copy|Paste|Delete Undo Goto Session Goto Track Find/Find Next Preferences - Specifying Lead-In/Lead-Out For Sessions & Tracks Preferences - Specifying SCSI ID Preferences - How To Set The SCSI Identifier Preferences - CD-ROM Latency Emulating The CDROM Stopping The Emulation Restrictions On The Emulation Important Notes On Using The CD-ROM Emulator Log File Name | Preload Buffers

## CD-ROM Emulator Q & A

The Jaguar CD-ROM: Programming, Procedures, and Guidelines

## |The Jaguar Voice Modem

The Jaguar Voice Modem Introduction Modem Interface Data Communications & Bandwidth Control Flow Call Hang Up Answer Sequence Parsing The Received Data Call Waiting

Comment Reference For Voice Plus Data Initiate-Report Software Reset Change Host Baud Rate to 19200 Set Data Packet Size Dial Number | Transmit DTMF Tone Poll DTMF Detector Report Handshake Status Set Voice Volume Set Voice Sampling Frequency Send Real Time Data Report Dial Tone Detector Unsolicited Reponse Reference Receive Real Time Data Packet Error Status Call Waiting Detected Line Lost

## Jaguar Workshop Series

#1 - Minimum Object List Update #2 - Moving A Bitmap With The Object Processor #3 - Clipping A Bitmap Object With The Object Processor #4 - Scaling A Bitmap Object With The Object Processor #6 - GPU Interrupt Object Processing #12 - Rotating A Bitmap With The Blitter

## Sample Programs

Jaguar Mandlebrot/Fractal Demo JagLine, JagSlant, JagBlock, JagSkew, JagShade Joypad Reading Example Analog Joystick Example EEPROM Example RGB True Color Bitmap Display Example Simple DSP Waveform Output Blitter Demo

Jaguar JPEG Decompression Example Jaguar Synth Demo 3D Rendering & Texture Mapping Demo

## Libraries

## 3D Graphics

3DS2JAG Object/Texture Conversion Utility Transformation & Display Routines 3D Demo program

## Jaguar JPEG

Using The Compression Utilities Anatomy of a JAGPEG Image Subsampling Let's Compress Some Images DEJAG Decompression Routines To Use DEJAG Preparing DEHUFF.DAT With Locate TESTJPG Sample Program Excerpt From TEST.S

## Cinepak Video Decompression & Playback

## Networking

## Music

The Jaguar Synth Jaguar Sound Tool User Guide The Jaguar Music Driver Parse Utility Merge Utility SNDCOMP Utility

Processing a MIDI File For the Atari Jaguar Introduction About The Jaguar Music System Terminology Procedure Summary Step by Step Procedure More About Voicing Samples

Looping MIDI Files Example Files

## QSound For Jaguar

Using QSound for Jaguar The QSOUND.OT Module How To Contact QSound Labs QDEMO - The QSound Demo Program

## |Cinepak for Jaguar

Introduction Cinepak Decompressor 68000 Module GPU Module Flags Auxiliary Data Jaguar Film Format Smooth Format Chunky Format Layout of CD-ROM Sample Playback Code Modules Supplied Memory Map Key Parameters Key Variables Utilities Audio Playback Interrupt Handling Buffer Management Frame Rate Control Code Walkthough Error Trapping Jaguar Cinepak Utilities Movie To Film

## RGB-To-CRY

## Smooth To Chunky

Converts a Jaguar Film from RGB to CRY format Converts a Jaguar Film from Smooth Format to Chunky Format Converts a Jaguar Film File into an AIFF File FILM To AIFF

## Sample Jaguar Films

## References

Trademark & Copyright Notice

## Tools

(The main documentation for some tools is provided in separate sections)

## Madmac Macro Assembler

Commandline Options Summary of New Assembly Directives Notes On Assembly Directives Miscellaneous Notes

## ALN Linker

Commandline Options

## DB (WDB/RGBJAG) Debugger

Commandline Options Debugger Messages

## GASM & LTXCONV

## Utilities

AR68 Archive Utility

The AR68 program creates object module archive library files that can be used with the ALN linker.

## DUMP Utility

## SIZE Utility

The SIZE utility analyzes an executable program file or object module file and prints information about the sizes and load addresses of the various program segments, and optionally a list of the symbols defined within the file.

## FILEFIX Utility

Breaks down an executable program file into separate files for the TEXT, DATA, and symbol table segments, and outputs a script file to load them into the Alpine Board.

## STRIP Utility

Removes symbols from an executable program file

## FGREP Urility

Fast General Regular Expression Parser. This program will search text files for a specified string pattern and tell you which files match or not.

## LS Utility

This is a UNIX-style list-files utility which has some options the standard DIR' command does not.

## MAKE Utility

This is a utility used to build your program files from your source code files by compiling only those files which have been changed since they were previously compiled.

## GULAM Shell

The GULAM shell is a UNIX C-Shell clone for the Atari computer, which normally has no standard commandline shell.

## 3DS2JAG Utility

The 3DS2JAG Utility converts AutoCAD 3D Studio objects into a format that can be used with the 3D Graphics libraries. (See the Libraries chapter.)

## PARSE Utility

The PARSE utility converts standard MIDI files to work with the Jaguar Music Driver. (See the Libraries chapter.)

The SNDCOMP utility compresses digital sound samples. (See the Libraries chapter.)

## SNDCOMP Utility

## Appendices

## Frequently Asked Questions About Jaguar

About the Developer Package About Problems With the Development Software or System About Documentation Clarification

About Programming

About Documentation Bugs & Additions About Hardware Features

## Atari-Based Development System Information

Describes the difference between an Atari-based development system and a PC-based development system.

## Jaguar Development Standards

Jaguar Software Experience Approved Manufacturer Production Guidelines Compatibility Coding And Content Verification Gift Box Content Descriptor1 Manufacturing

Compatibility Assurance Holograms And Royalty Additional Documentation

## Madmac Macro Assembler

)

Introduction The Command Line Command Line Options Using Madmac Interactive Mode Things You Should Be Aware Of Forward Branches Text File Format Statements Equates Symbols and Scope Keywords Constants Strings Register Lists Expressions Types Unary Operators Binary Operators Special Forms Example Expressions Directives Notes On Assembly Directives Macros Parameter Substitution Macro Invocation Example Macros Repeat Blocks

•

68000 Mode Addressing Modes Branches

Linker Constants Optimizations And Translations

Jaguar GPU/DSP Mode Condition Codes Optimizations and Translations 6502 Support Object Code Format Error Messages When Things Go Wrong Warnings Fatal Errors Errors

## ALN Linker

Introduction The Command Line Command Line Options Using ALN Filenames And The Library Path Absolute Linking File Symbols File Formats Alcyon Format Files Alcyon Format Object Modules Alcyon (GEMDOS) Format Relocatable Executable Program Files Alcyon (GEMDOS) Relocation Information Alcyon-Format Absolute Object Modules (Jaguar Executable Program) Alcyon Format Archive Libraries Alcyon Symbol Format BSD|COFF File Formats BSD-Format Object Modules COFF-Format Absolute Executable Program Files DOINDEX - Archives and their Indices Duplicate Symbols In Modules Unused Modules In Libraries

Error Messages

## DB - The Atari Debugger

(This section contains the main documentation for the DB Debugger (AKA "RDBJAG" and "WDB").

See also the addendum in the Tools section.)

DB: The Atari Debugger Expressions, Ranges, And Strings The Client, Breakpoints, and Checkpoints: An Overview Commands The Client, Breakpoints, and Checkpoints: Detail Symbols And Debugger Variables Procedures, IF, GOTO, DEFER, and ALIAS Operating System Considerations Remote Debugging

## GASM Macro Assembler & LTXConv

Introduction Command Line Source Line Format Name Spaces Identifers Registers Labels Integer Constants Floating Point Constants Strings Expressions Addressing Modes Error Reporting Instruction Optimization Code Safety Checks Relocation and Linking Macros Assembler Directives