//__BIGPEMU_SCRIPT_MODULE__
//__BIGPEMU_META_DESC__		"Gamebench headless inspection module (registers, DRAM dump, HW watchpoints, BP profiler, JagPad input replay)."
//__BIGPEMU_META_AUTHOR__	"Gamebench"

#include "bigpcrt.h"

#define MAX_BPS 8
#define MAX_INPUTS 64

static int sOnLoadEvent = -1;
static int sOnEmuFrame = -1;
static int sOnInputFrame = -1;

static uint32_t sDumpFrame = 0;
static uint32_t sDumpAddr = 0;
static uint32_t sDumpSize = 0;
static uint32_t sWatchStart = 0;
static uint32_t sWatchEnd = 0;
static uint32_t sDidDump = 0;
static uint32_t sDidProf = 0;
static uint64_t sWatchLogFh = 0;
static uint32_t sWatchHits = 0;

static uint32_t sBpAddrs[MAX_BPS];
static uint32_t sBpHits[MAX_BPS];
static uint32_t sBpCount = 0;

typedef struct
{
	uint32_t mStartFrame;
	uint32_t mEndFrame;
	uint32_t mMask;
} TInputSpan;

static TInputSpan sInputs[MAX_INPUTS];
static uint32_t sInputSpanCount = 0;
static uint32_t sInputsApplied = 0;

static void parse_config()
{
	uint64_t fh = fs_open_user("jagharness_cmd.txt", 0);
	if (!fh)
	{
		return;
	}
	uint64_t sz = fs_get_size(fh);
	if (sz > 0 && sz < 4096)
	{
		char buf[4096];
		fs_read(buf, sz, fh);
		buf[sz] = 0;

		uint32_t pos = 0;
		while (pos < (uint32_t)sz)
		{
			char line[256];
			uint32_t li = 0;
			while (pos < (uint32_t)sz && buf[pos] != '\n' && buf[pos] != '\r' && li < 255)
			{
				line[li++] = buf[pos++];
			}
			line[li] = 0;
			while (pos < (uint32_t)sz && (buf[pos] == '\n' || buf[pos] == '\r'))
			{
				++pos;
			}
			if (li == 0)
			{
				continue;
			}

			uint32_t a = 0, b = 0, c = 0;
			if (strnicmp(line, "dump ", 5) == 0)
			{
				if (sscanf(line + 5, "%u %x %x", &a, &b, &c) == 3)
				{
					sDumpFrame = a;
					sDumpAddr = b;
					sDumpSize = c;
				}
			}
			else if (strnicmp(line, "watch ", 6) == 0)
			{
				if (sscanf(line + 6, "%x %x", &a, &b) == 2)
				{
					sWatchStart = a;
					sWatchEnd = b;
				}
			}
			else if (strnicmp(line, "bp ", 3) == 0 && sBpCount < MAX_BPS)
			{
				if (sscanf(line + 3, "%x", &a) == 1)
				{
					sBpAddrs[sBpCount++] = a;
				}
			}
			else if (strnicmp(line, "input ", 6) == 0 && sInputSpanCount < MAX_INPUTS)
			{
				if (sscanf(line + 6, "%u %u %x", &a, &b, &c) == 3)
				{
					sInputs[sInputSpanCount].mStartFrame = a;
					sInputs[sInputSpanCount].mEndFrame = b;
					sInputs[sInputSpanCount].mMask = c;
					++sInputSpanCount;
				}
			}
		}
	}
	fs_close(fh);
}

static uint32_t on_rw_watch(uint32_t *pData, const uint32_t dataAddr, const uint32_t dataSize, const uint32_t rwMask)
{
	if (sWatchLogFh && sWatchHits < 4096)
	{
		const uint32_t isWrite = (rwMask & BIGPEMU_HANDLER_MASK_WRITE) ? 1 : 0;
		const uint32_t val = (isWrite && pData) ? *pData : 0;
		char line[128];
		int n = sprintf(
			line,
			"%llu %s%u 0x%06X 0x%08X pc=0x%06X\n",
			(unsigned long long)bigpemu_jag_get_frame_count(),
			isWrite ? "W" : "R",
			dataSize,
			dataAddr,
			val,
			bigpemu_jag_m68k_get_pc()
		);
		fs_write(line, n, sWatchLogFh);
		++sWatchHits;
	}
	return 0;
}

static void on_m68k_bp(const uint32_t addr)
{
	for (uint32_t i = 0; i < sBpCount; ++i)
	{
		if (sBpAddrs[i] == addr)
		{
			++sBpHits[i];
			break;
		}
	}
}

static void write_prof()
{
	uint64_t pfh = fs_open_user("jagharness_prof.txt", 1);
	if (!pfh)
	{
		return;
	}
	char buf[256];
	int n = sprintf(
		buf,
		"frames=%llu\nexec_time_s=%.6f\nis_ntsc=%u\ninputs_applied=%u\n",
		(unsigned long long)bigpemu_jag_get_frame_count(),
		bigpemu_jag_get_exec_time(),
		bigpemu_jag_is_ntsc(),
		sInputsApplied
	);
	fs_write(buf, n, pfh);
	for (uint32_t i = 0; i < sBpCount; ++i)
	{
		n = sprintf(buf, "bp_0x%06X=%u\n", sBpAddrs[i], sBpHits[i]);
		fs_write(buf, n, pfh);
	}
	fs_close(pfh);
	sDidProf = 1;
}

static void dump_state()
{
	uint64_t rfh = fs_open_user("jagharness_regs.txt", 1);
	if (rfh)
	{
		char buf[1024];
		int n = sprintf(
			buf,
			"frame=%llu\nm68k_pc=0x%08X\ngpu_pc=0x%08X\ndsp_pc=0x%08X\n",
			(unsigned long long)bigpemu_jag_get_frame_count(),
			bigpemu_jag_m68k_get_pc(),
			bigpemu_jag_gpu_get_pc(),
			bigpemu_jag_dsp_get_pc()
		);
		fs_write(buf, n, rfh);
		for (uint32_t i = 0; i < 8; ++i)
		{
			n = sprintf(buf, "d%u=0x%08X a%u=0x%08X\n", i, bigpemu_jag_m68k_get_dreg(i), i, bigpemu_jag_m68k_get_areg(i));
			fs_write(buf, n, rfh);
		}
		fs_close(rfh);
	}

	if (sDumpSize > 0 && sDumpSize <= 0x400000)
	{
		void *pMem = bigpemu_vm_alloc(sDumpSize);
		if (pMem)
		{
			bigpemu_jag_sysmemread(pMem, sDumpAddr, sDumpSize);
			uint64_t dfh = fs_open_user("jagharness_dram.bin", 1);
			if (dfh)
			{
				fs_write(pMem, sDumpSize, dfh);
				fs_close(dfh);
			}
			bigpemu_vm_free(pMem);
		}
	}

	write_prof();
}

static uint32_t on_input_frame(const int eventHandle, void *pEventData)
{
	if (!pEventData || sInputSpanCount == 0)
	{
		return 0;
	}
	TBigPEmuInputFrameParams *pParams = (TBigPEmuInputFrameParams *)pEventData;
	if (pParams->mInputCount == 0 || !pParams->mpInputs)
	{
		return 0;
	}
	const uint64_t f = bigpemu_jag_get_frame_count();
	uint32_t mask = 0;
	for (uint32_t i = 0; i < sInputSpanCount; ++i)
	{
		if (f >= (uint64_t)sInputs[i].mStartFrame && f <= (uint64_t)sInputs[i].mEndFrame)
		{
			mask |= sInputs[i].mMask;
		}
	}
	if (mask)
	{
		pParams->mpInputs[0].mButtons |= mask;
		++sInputsApplied;
	}
	return 0;
}

static uint32_t on_sw_loaded(const int eventHandle, void *pEventData)
{
	sDidDump = 0;
	sWatchHits = 0;
	sInputsApplied = 0;
	for (uint32_t i = 0; i < sBpCount; ++i)
	{
		sBpHits[i] = 0;
		bigpemu_jag_m68k_bp_add(sBpAddrs[i], on_m68k_bp);
	}
	if (sWatchEnd > sWatchStart)
	{
		if (!sWatchLogFh)
		{
			sWatchLogFh = fs_open_user("jagharness_rw.log", 1);
		}
		bigpemu_jag_set_rw_handler(on_rw_watch, sWatchStart, sWatchEnd, BIGPEMU_HANDLER_MASK_READ | BIGPEMU_HANDLER_MASK_WRITE);
	}
	return 0;
}

static uint32_t on_emu_frame(const int eventHandle, void *pEventData)
{
	if (!sDidDump && sDumpFrame > 0 && bigpemu_jag_get_frame_count() >= sDumpFrame)
	{
		sDidDump = 1;
		dump_state();
	}
	return 0;
}

void bigp_init()
{
	void *pMod = bigpemu_get_module_handle();
	parse_config();
	sOnLoadEvent = bigpemu_register_event_sw_loaded(pMod, on_sw_loaded);
	sOnEmuFrame = bigpemu_register_event_emu_thread_frame(pMod, on_emu_frame);
	sOnInputFrame = bigpemu_register_event_input_frame(pMod, on_input_frame);
}

void bigp_shutdown()
{
	if (!sDidProf)
	{
		write_prof();
	}
	void *pMod = bigpemu_get_module_handle();
	if (sOnLoadEvent >= 0)
	{
		bigpemu_unregister_event(pMod, sOnLoadEvent);
		sOnLoadEvent = -1;
	}
	if (sOnEmuFrame >= 0)
	{
		bigpemu_unregister_event(pMod, sOnEmuFrame);
		sOnEmuFrame = -1;
	}
	if (sOnInputFrame >= 0)
	{
		bigpemu_unregister_event(pMod, sOnInputFrame);
		sOnInputFrame = -1;
	}
	if (sWatchLogFh)
	{
		fs_close(sWatchLogFh);
		sWatchLogFh = 0;
	}
}
