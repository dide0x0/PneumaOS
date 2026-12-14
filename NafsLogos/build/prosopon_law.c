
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
    buffer[index] = 0;
    if (value < 0) {
        magnitude = (nafs_u64)(-(value + 1)) + 1;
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
    if (value < 0) {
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
    state->frame = frame;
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

static int nafs_ledger_debit(NafsLedger *ledger, nafs_u64 amount, NafsFault *fault) {
    if (!nafs_budget_check(&nafs_runtime, amount, fault)) {
        return 0;
    }
    ledger->debit += amount;
    ledger->live += amount;
    nafs_runtime.spent += amount;
    return 1;
}

static void nafs_ledger_credit(NafsLedger *ledger, nafs_u64 amount, int settle) {
    if (settle != 0) {
        ledger->credit = ledger->debit;
        ledger->live = 0;
    } else {
        ledger->credit += amount;
        ledger->live = ledger->live > amount ? ledger->live - amount : 0;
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
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left + (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        return left + right;
    }
    return left + right;
}

static nafs_i64 nafs_sub(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left - (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        nafs_i64 result = left - right;
        if (result < 0 && nafs_runtime.budget_set != 0 && (nafs_u64)(-result) > nafs_runtime.budget) {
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
    if (right == 0) {
        nafs_fault_set(fault, NAFS_INQISAM, "division by zero", 0);
        return 0;
    }
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left / (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO && left % right != 0) {
        nafs_fault_set(fault, NAFS_INQISAM, "inexact ratio split", 0);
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
    return !nafs_gt(left, right, fault);
}

static nafs_i64 nafs_ge(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    return !nafs_lt(left, right, fault);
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
        nafs_fault_set(fault, NAFS_INQISAM, "khaos outside id", 0);
        return 0;
    }
    return value;
}

static int nafs_check(NafsFault *fault) {
    return fault->code == NAFS_OK;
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

static nafs_i64 nafs_v_1_metron;
static nafs_i64 nafs_v_2_orexis;
static nafs_i64 nafs_v_3_dynami;
static nafs_i64 nafs_v_4_eikona;
static NafsLedger nafs_l_1_logistis;
static int nafs_h_1_active;
static int nafs_run(NafsSink sink) {
    NafsFault fault;
    nafs_i64 nafs_result = 0;
    int nafs_handled = 0;
    fault.code = NAFS_OK;
    fault.message = 0;
    fault.line = 0;
    nafs_sink = sink;
    nafs_runtime.frame = NAFS_FRAME_EGO;
    nafs_runtime.budget = 0;
    nafs_runtime.spent = 0;
    nafs_runtime.budget_set = 0;
    (void)nafs_result;
    (void)nafs_handled;
    nafs_text("ritual kriti ousia=mudir\n");
        nafs_v_1_metron = 40;
        if (!nafs_check(&fault)) { goto nafs_done; }
        nafs_v_2_orexis = 6;
        if (!nafs_check(&fault)) { goto nafs_done; }
        nafs_v_3_dynami = 3;
        if (!nafs_check(&fault)) { goto nafs_done; }
        nafs_v_4_eikona = 7;
        if (!nafs_check(&fault)) { goto nafs_done; }
        nafs_frame_switch(&nafs_runtime, NAFS_FRAME_EGO);
        if (!(nafs_guard_gt(nafs_v_2_orexis, 5, &fault))) {
            nafs_fault_set(&fault, NAFS_APORIA, "orexis must stay above five", 7);
            goto nafs_done;
        }
        nafs_text("theoria ");
        nafs_say_i64(nafs_v_1_metron);
        if (!nafs_check(&fault)) { goto nafs_done; }
        nafs_text("\n");
        nafs_text("theoria measured\n");
        if (nafs_guard_gt(nafs_v_2_orexis, 10, &fault)) {
            nafs_text("qal deep\n");
        } else if (nafs_guard_gt(nafs_v_2_orexis, 5, &fault)) {
            nafs_text("qal middle\n");
        } else {
            nafs_text("qal shallow\n");
        }
        nafs_text("sharika tameion enter\n");
        {
            NafsFrameState nafs_saved_company = nafs_runtime;
            nafs_budget_set(&nafs_runtime, (nafs_u64)(50));
            if (!nafs_check(&fault)) { goto nafs_done; }
            nafs_l_1_logistis.debit = 0;
            nafs_l_1_logistis.credit = 0;
            nafs_l_1_logistis.live = 0;
            nafs_text("daftar logistis opened\n");
            if (!nafs_ledger_debit(&nafs_l_1_logistis, (nafs_u64)(10), &fault)) { goto nafs_done; }
            nafs_text("ledger logistis istithmar debit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.debit);
            nafs_text(" credit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.credit);
            nafs_text(" live=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.live);
            nafs_text("\n");
            if (!nafs_ledger_debit(&nafs_l_1_logistis, (nafs_u64)(10), &fault)) { goto nafs_done; }
            nafs_text("ledger logistis istithmar debit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.debit);
            nafs_text(" credit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.credit);
            nafs_text(" live=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.live);
            nafs_text("\n");
            nafs_ledger_credit(&nafs_l_1_logistis, (nafs_u64)(20), 0);
            if (!nafs_check(&fault)) { goto nafs_done; }
            nafs_text("ledger logistis tasfiya debit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.debit);
            nafs_text(" credit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.credit);
            nafs_text(" live=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.live);
            nafs_text("\n");
            nafs_ledger_credit(&nafs_l_1_logistis, 0, 1);
            nafs_text("ledger logistis katharsis debit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.debit);
            nafs_text(" credit=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.credit);
            nafs_text(" live=");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.live);
            nafs_text("\n");
            nafs_text("qal ");
            nafs_say_i64(((nafs_i64)(nafs_l_1_logistis.debit - nafs_l_1_logistis.credit)));
            if (!nafs_check(&fault)) { goto nafs_done; }
            nafs_text("\n");
            if (!nafs_ledger_seal(&nafs_l_1_logistis, &fault)) { goto nafs_done; }
            nafs_runtime = nafs_saved_company;
            nafs_text("sharika tameion seal ");
            nafs_text("logistis:");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.debit);
            nafs_text("/");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.credit);
            nafs_text("/");
            nafs_say_i64((nafs_i64)nafs_l_1_logistis.live);
            nafs_text("\n");
        }
        nafs_h_1_active = 1;
        nafs_fault_set(&fault, NAFS_APORIA, "deliberate doubt", 33);
        goto nafs_done;
        nafs_result = nafs_add(nafs_v_3_dynami, nafs_v_4_eikona, &fault);
        if (!nafs_check(&fault)) { goto nafs_done; }
        nafs_text("arbah ");
        nafs_say_i64(nafs_result);
        nafs_text("\n");
    goto nafs_done;
nafs_handler_1:
    {
    NafsFrameState nafs_handler_saved = nafs_runtime;
        nafs_text("qal aporia caught\n");
    nafs_runtime = nafs_handler_saved;
    }
    goto nafs_done;
nafs_done:
    if (!nafs_handled && nafs_h_1_active && fault->code == NAFS_APORIA) {
        nafs_handled = 1;
        nafs_h_1_active = 0;
        fault->code = NAFS_OK;
        goto nafs_handler_1;
    }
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
