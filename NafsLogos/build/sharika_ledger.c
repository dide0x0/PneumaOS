
typedef unsigned char nafs_u8;
typedef signed char nafs_i8;
typedef unsigned short nafs_u16;
typedef signed short nafs_i16;
typedef unsigned int nafs_u32;
typedef signed int nafs_i32;
typedef unsigned long long nafs_u64;
typedef signed long long nafs_i64;

typedef void (*NafsSink)(const char *text, nafs_u64 length);

typedef enum {
    NAFS_FRAME_ID = 0,
    NAFS_FRAME_EGO = 1,
    NAFS_FRAME_SUPEREGO = 2
} NafsFrame;

typedef enum {
    NAFS_OK = 0,
    NAFS_INQISAM = 1,
    NAFS_KHASARA = 2,
    NAFS_IFLAS = 3,
    NAFS_APORIA = 4
} NafsFaultCode;

typedef struct {
    NafsFaultCode code;
    const char *message;
    nafs_u64 line;
} NafsFault;

typedef struct {
    NafsFrame frame;
    NafsFrame frame_stack[64];
    nafs_u64 frame_depth;
    nafs_u64 budget;
    nafs_u64 spent;
    int budget_set;
} NafsFrameState;

typedef struct {
    nafs_u64 debit;
    nafs_u64 credit;
    nafs_u64 live;
} NafsLedger;

static NafsSink nafs_sink;
static NafsFrameState nafs_runtime;

static void nafs_fault_set(NafsFault *fault, NafsFaultCode code, const char *message, nafs_u64 line) {
    if (fault->code == NAFS_OK) {
        fault->code = code;
        fault->message = message;
        fault->line = line;
    }
}

static void nafs_emit(const char *text, nafs_u64 length) {
    if (nafs_sink != 0) {
        nafs_sink(text, length);
    }
}

static void nafs_text(const char *text) {
    nafs_u64 length = 0;
    while (text[length] != 0) {
        length++;
    }
    nafs_emit(text, length);
}

static void nafs_say_i64(nafs_i64 value) {
    char buffer[32];
    nafs_u64 magnitude;
    int index = 31;
    int negative = 0;
    buffer[index] = 0;
    if (value < 0 && nafs_runtime.frame == NAFS_FRAME_ID) {
        magnitude = (nafs_u64)value;
    } else if (value < 0) {
        magnitude = (nafs_u64)(-(value + 1)) + 1;
        negative = 1;
    } else {
        magnitude = (nafs_u64)value;
    }
    if (magnitude == 0) {
        buffer[--index] = '0';
    } else {
        while (magnitude != 0) {
            buffer[--index] = (char)('0' + (magnitude % 10));
            magnitude /= 10;
        }
    }
    if (negative != 0) {
        buffer[--index] = '-';
    }
    {
        nafs_u64 length = 0;
        while (buffer[index + (int)length] != 0) {
            length++;
        }
        nafs_emit(buffer + index, length);
    }
}

static void nafs_frame_switch(NafsFrameState *state, NafsFrame frame) {
    if (state->frame_depth < 64) {
        state->frame_stack[state->frame_depth] = state->frame;
        state->frame_depth++;
    }
    state->frame = frame;
}

static void nafs_frame_pop(NafsFrameState *state) {
    if (state->frame_depth > 0) {
        state->frame_depth--;
        state->frame = state->frame_stack[state->frame_depth];
    }
}

static void nafs_budget_reset(NafsFrameState *state) {
    state->budget = 0;
    state->spent = 0;
    state->budget_set = 0;
}

static void nafs_budget_set(NafsFrameState *state, nafs_u64 amount) {
    state->budget = amount;
    state->spent = 0;
    state->budget_set = 1;
}

static int nafs_budget_check(NafsFrameState *state, nafs_u64 amount, NafsFault *fault) {
    if (state->budget_set != 0 && state->spent + amount > state->budget) {
        nafs_fault_set(fault, NAFS_IFLAS, "raasmal exceeded", 0);
        return 0;
    }
    return 1;
}

static int nafs_ledger_debit(NafsLedger *ledger, nafs_i64 amount, NafsFault *fault) {
    if (amount < 0) {
        nafs_fault_set(fault, NAFS_INQISAM, "negative istithmar", 0);
        return 0;
    }
    if (!nafs_budget_check(&nafs_runtime, (nafs_u64)amount, fault)) {
        return 0;
    }
    ledger->debit += (nafs_u64)amount;
    ledger->live += (nafs_u64)amount;
    nafs_runtime.spent += (nafs_u64)amount;
    return 1;
}

static void nafs_ledger_credit(NafsLedger *ledger, nafs_i64 amount, int settle, NafsFault *fault) {
    if (settle != 0) {
        if (ledger->debit > ledger->credit) {
            ledger->credit = ledger->debit;
        }
        ledger->live = 0;
    } else {
        if (amount < 0) {
            nafs_fault_set(fault, NAFS_INQISAM, "negative tasfiya", 0);
            return;
        }
        ledger->credit += (nafs_u64)amount;
        ledger->live = ledger->live > (nafs_u64)amount ? ledger->live - (nafs_u64)amount : 0;
    }
}

static int nafs_ledger_seal(NafsLedger *ledger, NafsFault *fault) {
    if (ledger->debit != ledger->credit) {
        nafs_fault_set(fault, NAFS_IFLAS, "unbalanced daftar", 0);
        return 0;
    }
    if (ledger->live != 0) {
        nafs_fault_set(fault, NAFS_IFLAS, "live istithmar remains", 0);
        return 0;
    }
    return 1;
}

static nafs_i64 nafs_add(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left + (nafs_u64)right);
    }
    return left + right;
}

static nafs_i64 nafs_sub(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left - (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        nafs_i64 result = left - right;
        if (result < 0 && nafs_runtime.budget_set != 0 && (nafs_u64)(-(result + 1)) + 1 > nafs_runtime.budget) {
            nafs_fault_set(fault, NAFS_IFLAS, "negative settlement exceeds raasmal", 0);
        }
        return result;
    }
    return left - right;
}

static nafs_i64 nafs_mul(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left * (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        nafs_i64 result = left * right;
        if (nafs_runtime.budget_set != 0 && result > (nafs_i64)nafs_runtime.budget) {
            nafs_fault_set(fault, NAFS_IFLAS, "contract scaling exceeds raasmal", 0);
        }
        return result;
    }
    return left * right;
}

static nafs_i64 nafs_div(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        if ((nafs_u64)right == 0) {
            nafs_fault_set(fault, NAFS_INQISAM, "raw division by zero", 0);
            return 0;
        }
        return (nafs_i64)((nafs_u64)left / (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        if (right == 0 || left % right != 0) {
            nafs_fault_set(fault, NAFS_INQISAM, "inexact superego ratio split", 0);
            return 0;
        }
        return left / right;
    }
    if (right == 0) {
        nafs_fault_set(fault, NAFS_INQISAM, "signed division by zero", 0);
        return 0;
    }
    return left / right;
}

static nafs_i64 nafs_gt(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left > (nafs_u64)right;
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO && left <= right) {
        nafs_fault_set(fault, NAFS_IFLAS, "budget headroom check failed", 0);
        return 0;
    }
    return left > right;
}

static nafs_i64 nafs_guard_gt(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left > (nafs_u64)right;
    }
    return left > right;
}

static nafs_i64 nafs_lt(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left < (nafs_u64)right;
    }
    return left < right;
}

static nafs_i64 nafs_le(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left <= (nafs_u64)right;
    }
    return left <= right;
}

static nafs_i64 nafs_ge(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left >= (nafs_u64)right;
    }
    return left >= right;
}

static nafs_i64 nafs_eq(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    return left == right;
}

static nafs_i64 nafs_ne(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    return left != right;
}

static nafs_i64 nafs_neg(nafs_i64 value, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)(0 - (nafs_u64)value);
    }
    return -value;
}

static nafs_i64 nafs_khaos(nafs_i64 value, NafsFault *fault) {
    if (nafs_runtime.frame != NAFS_FRAME_ID) {
        nafs_fault_set(fault, NAFS_INQISAM, "khaos dereference outside id", 0);
        return 0;
    }
    return value;
}

static int nafs_check(NafsFault *fault) {
    return fault->code == NAFS_OK;
}

static void nafs_khatar_caught(NafsFault *fault) {
    nafs_text("khatar ");
    if (fault->code == NAFS_INQISAM) {
        nafs_text("inqisam");
    } else if (fault->code == NAFS_KHASARA) {
        nafs_text("khasara");
    } else if (fault->code == NAFS_IFLAS) {
        nafs_text("iflas");
    } else if (fault->code == NAFS_APORIA) {
        nafs_text("aporia");
    }
    nafs_text(" caught\n");
}

static void nafs_fault_emit(NafsFault *fault) {
    if (fault->code == NAFS_INQISAM) {
        nafs_text("fault inqisam ");
    } else if (fault->code == NAFS_KHASARA) {
        nafs_text("fault khasara ");
    } else if (fault->code == NAFS_IFLAS) {
        nafs_text("fault iflas ");
    } else if (fault->code == NAFS_APORIA) {
        nafs_text("fault aporia ");
    }
    if (fault->message != 0) {
        nafs_text(fault->message);
    }
    nafs_text("\n");
}

static NafsLedger nafs_l_1_kitab;
static NafsLedger nafs_l_2_safqa;
static int nafs_run(NafsSink sink) {
    NafsFault fault;
    nafs_i64 nafs_result = 0;
    int nafs_resume = 0;
    int nafs_resume_stack[64];
    int nafs_resume_depth = 0;
    fault.code = NAFS_OK;
    fault.message = 0;
    fault.line = 0;
    nafs_sink = sink;
    nafs_runtime.frame = NAFS_FRAME_EGO;
    nafs_runtime.frame_depth = 0;
    nafs_runtime.budget = 0;
    nafs_runtime.spent = 0;
    nafs_runtime.budget_set = 0;
    (void)nafs_result;
    (void)nafs_resume;
    (void)nafs_resume_stack;
    (void)nafs_resume_depth;
    nafs_text("ritual daftari ousia=mudir\n");
    nafs_u64 nafs_fd_1 = nafs_runtime.frame_depth;
    nafs_text("sharika bayt enter\n");
    {
        NafsFrameState nafs_saved_company = nafs_runtime;
        nafs_budget_reset(&nafs_runtime);
        nafs_u64 nafs_fd_2 = nafs_runtime.frame_depth;
        if (100 < 0) {
        nafs_fault_set(&fault, NAFS_IFLAS, "negative raasmal", 3);
                nafs_resume = 2; goto nafs_fault;
        }
        nafs_budget_set(&nafs_runtime, (nafs_u64)(100));
        if (!nafs_check(&fault)) { nafs_resume = 2; goto nafs_fault; }
        nafs_text("raasmal ");
        nafs_say_i64(100);
        nafs_text("\n");
        nafs_l_1_kitab.debit = 0;
        nafs_l_1_kitab.credit = 0;
        nafs_l_1_kitab.live = 0;
        nafs_text("daftar kitab opened\n");
        nafs_u64 nafs_fd_3 = nafs_runtime.frame_depth;
        if (!nafs_ledger_debit(&nafs_l_1_kitab, (nafs_i64)(10), &fault)) { nafs_resume = 4; goto nafs_fault; }
        nafs_text("ledger kitab istithmar debit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.debit);
        nafs_text(" credit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.credit);
        nafs_text(" live=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.live);
        nafs_text("\n");
        if (!nafs_ledger_debit(&nafs_l_1_kitab, (nafs_i64)(20), &fault)) { nafs_resume = 5; goto nafs_fault; }
        nafs_text("ledger kitab istithmar debit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.debit);
        nafs_text(" credit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.credit);
        nafs_text(" live=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.live);
        nafs_text("\n");
        nafs_ledger_credit(&nafs_l_1_kitab, (nafs_i64)(5), 0, &fault);
        if (!nafs_check(&fault)) { nafs_resume = 6; goto nafs_fault; }
        nafs_text("ledger kitab tasfiya debit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.debit);
        nafs_text(" credit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.credit);
        nafs_text(" live=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.live);
        nafs_text("\n");
        nafs_ledger_credit(&nafs_l_1_kitab, (nafs_i64)(15), 0, &fault);
        if (!nafs_check(&fault)) { nafs_resume = 7; goto nafs_fault; }
        nafs_text("ledger kitab tasfiya debit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.debit);
        nafs_text(" credit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.credit);
        nafs_text(" live=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.live);
        nafs_text("\n");
        nafs_i64 nafs_say_1 = (nafs_i64)(((nafs_i64)nafs_l_1_kitab.debit));
        if (!nafs_check(&fault)) { nafs_resume = 8; goto nafs_fault; }
        nafs_text("qal ");
        nafs_say_i64(nafs_say_1);
        nafs_text("\n");
        nafs_i64 nafs_say_2 = (nafs_i64)(((nafs_i64)nafs_l_1_kitab.credit));
        if (!nafs_check(&fault)) { nafs_resume = 9; goto nafs_fault; }
        nafs_text("qal ");
        nafs_say_i64(nafs_say_2);
        nafs_text("\n");
        nafs_i64 nafs_say_3 = (nafs_i64)(((nafs_i64)(nafs_l_1_kitab.debit - nafs_l_1_kitab.credit)));
        if (!nafs_check(&fault)) { nafs_resume = 10; goto nafs_fault; }
        nafs_text("qal ");
        nafs_say_i64(nafs_say_3);
        nafs_text("\n");
        nafs_i64 nafs_say_4 = (nafs_i64)(((nafs_i64)nafs_l_1_kitab.live));
        if (!nafs_check(&fault)) { nafs_resume = 11; goto nafs_fault; }
        nafs_text("qal ");
        nafs_say_i64(nafs_say_4);
        nafs_text("\n");
        nafs_ledger_credit(&nafs_l_1_kitab, (nafs_i64)(0), 1, &fault);
        if (!nafs_check(&fault)) { nafs_resume = 12; goto nafs_fault; }
        nafs_text("ledger kitab tasfiya debit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.debit);
        nafs_text(" credit=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.credit);
        nafs_text(" live=");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.live);
        nafs_text("\n");
        while (nafs_runtime.frame_depth > nafs_fd_3) { nafs_frame_pop(&nafs_runtime); }
        nafs_text("sharika suq enter\n");
        {
            NafsFrameState nafs_saved_company = nafs_runtime;
            nafs_budget_reset(&nafs_runtime);
            nafs_u64 nafs_fd_4 = nafs_runtime.frame_depth;
            if (40 < 0) {
        nafs_fault_set(&fault, NAFS_IFLAS, "negative raasmal", 16);
                    nafs_resume = 14; goto nafs_fault;
            }
            nafs_budget_set(&nafs_runtime, (nafs_u64)(40));
            if (!nafs_check(&fault)) { nafs_resume = 14; goto nafs_fault; }
            nafs_text("raasmal ");
            nafs_say_i64(40);
            nafs_text("\n");
            nafs_l_2_safqa.debit = 0;
            nafs_l_2_safqa.credit = 0;
            nafs_l_2_safqa.live = 0;
            nafs_text("daftar safqa opened\n");
            nafs_u64 nafs_fd_5 = nafs_runtime.frame_depth;
            if (!nafs_ledger_debit(&nafs_l_2_safqa, (nafs_i64)(12), &fault)) { nafs_resume = 16; goto nafs_fault; }
            nafs_text("ledger safqa istithmar debit=");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.debit);
            nafs_text(" credit=");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.credit);
            nafs_text(" live=");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.live);
            nafs_text("\n");
            nafs_ledger_credit(&nafs_l_2_safqa, (nafs_i64)(12), 0, &fault);
            if (!nafs_check(&fault)) { nafs_resume = 17; goto nafs_fault; }
            nafs_text("ledger safqa tasfiya debit=");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.debit);
            nafs_text(" credit=");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.credit);
            nafs_text(" live=");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.live);
            nafs_text("\n");
            nafs_i64 nafs_say_5 = (nafs_i64)(((nafs_i64)nafs_l_2_safqa.live));
            if (!nafs_check(&fault)) { nafs_resume = 18; goto nafs_fault; }
            nafs_text("qal ");
            nafs_say_i64(nafs_say_5);
            nafs_text("\n");
            while (nafs_runtime.frame_depth > nafs_fd_5) { nafs_frame_pop(&nafs_runtime); }
            while (nafs_runtime.frame_depth > nafs_fd_4) { nafs_frame_pop(&nafs_runtime); }
            if (!nafs_ledger_seal(&nafs_l_2_safqa, &fault)) {
        nafs_resume = 13; goto nafs_fault;
            }
            nafs_runtime = nafs_saved_company;
            nafs_text("sharika suq seal ");
            nafs_text("safqa:");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.debit);
            nafs_text("/");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.credit);
            nafs_text("/");
            nafs_say_i64((nafs_i64)nafs_l_2_safqa.live);
            nafs_text("\n");
        }
        nafs_text("qal outer seal\n");
        while (nafs_runtime.frame_depth > nafs_fd_2) { nafs_frame_pop(&nafs_runtime); }
        if (!nafs_ledger_seal(&nafs_l_1_kitab, &fault)) {
        nafs_resume = 1; goto nafs_fault;
        }
        nafs_runtime = nafs_saved_company;
        nafs_text("sharika bayt seal ");
        nafs_text("kitab:");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.debit);
        nafs_text("/");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.credit);
        nafs_text("/");
        nafs_say_i64((nafs_i64)nafs_l_1_kitab.live);
        nafs_text("\n");
    }
    nafs_result = 0;
    if (!nafs_check(&fault)) { nafs_resume = 20; goto nafs_fault; }
    nafs_text("arbah ");
    nafs_say_i64(nafs_result);
    nafs_text("\n");
    while (nafs_runtime.frame_depth > nafs_fd_1) { nafs_frame_pop(&nafs_runtime); }
    goto nafs_done;
nafs_fault:
    goto nafs_done;
nafs_done:
    if (!nafs_check(&fault)) {
        nafs_fault_emit(&fault);
        return (int)fault.code;
    }
    nafs_text("nihaya clean\n");
    return 0;
}
int nafs_entry(NafsSink sink) {
    return nafs_run(sink);
}
