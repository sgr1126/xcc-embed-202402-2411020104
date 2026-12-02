# ------------------------------------------------------------------------------
# 08-10_02_PWM_BreathingLED - reproducible command line build
#
# STM32CubeIDE stays the official IDE (.project/.cproject are kept valid), this
# Makefile rebuilds the same sources with the toolchain shipped by CubeIDE and
# is what produced the "0 error / 0 warning" evidence.
#
#   make                 breathing period 2000 ms -> build/08-10_02_PWM_BreathingLED.hex
#   make VARIANT=4s      breathing period 4000 ms -> build4s/...
#   make both            build both, copy the 4 s image next to the 2 s one
#   make clean
# ------------------------------------------------------------------------------

TARGET      := 08-10_02_PWM_BreathingLED

ifeq ($(VARIANT),4s)
BREATH_MS   := 4000
DEMO_MS     := 0
BUILD_DIR   := build4s
else ifeq ($(VARIANT),demo)
BREATH_MS   := 2000
DEMO_MS     := 4000
BUILD_DIR   := build_demo
else
BREATH_MS   := 2000
DEMO_MS     := 0
BUILD_DIR   := build
endif

OBJ_DIR     := $(BUILD_DIR)/obj
LDSCRIPT    := STM32F407ZETX_FLASH.ld
MAP_FILE    := $(BUILD_DIR)/$(TARGET).map

GCC_BIN     ?= C:/ST/STM32CubeIDE_2.2.0/STM32CubeIDE/plugins/com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32.14.3.rel1.win32_1.0.100.202602081740/tools/bin

CC          := $(GCC_BIN)/arm-none-eabi-gcc
AS          := $(GCC_BIN)/arm-none-eabi-gcc -x assembler-with-cpp
OBJCOPY     := $(GCC_BIN)/arm-none-eabi-objcopy
SIZE        := $(GCC_BIN)/arm-none-eabi-size

INCLUDES := \
  Core/Inc \
  Drivers/STM32F4xx_HAL_Driver/Inc \
  Drivers/STM32F4xx_HAL_Driver/Inc/Legacy \
  Drivers/CMSIS/Device/ST/STM32F4xx/Include \
  Drivers/CMSIS/Include

DEFS := USE_HAL_DRIVER STM32F407xx APP_BREATH_PERIOD_MS=$(BREATH_MS) APP_DEMO_AUTOCYCLE_MS=$(DEMO_MS)

MCU_FLAGS := -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard

CFLAGS := $(MCU_FLAGS) \
  -std=gnu11 -O0 -g3 \
  -Wall -Wextra -Wshadow -Wundef \
  -ffunction-sections -fdata-sections -fno-common \
  -MMD -MP \
  $(addprefix -I,$(INCLUDES)) $(addprefix -D,$(DEFS))

# Upstream ST HAL sources ignore some parameters by design; Core stays strict.
HAL_CFLAGS := $(CFLAGS) -Wno-unused-parameter

ASFLAGS := $(MCU_FLAGS) -g3

LDFLAGS := $(MCU_FLAGS) \
  -T$(LDSCRIPT) \
  -specs=nano.specs -specs=nosys.specs \
  -Wl,--gc-sections -Wl,-Map=$(MAP_FILE),-cref \
  -Wl,--print-memory-usage \
  -Wl,--start-group -lc -lm -Wl,--end-group

CORE_SOURCES := $(wildcard Core/Src/*.c)
HAL_SOURCES  := $(wildcard Drivers/STM32F4xx_HAL_Driver/Src/*.c)
ASM_SOURCES  := $(wildcard Core/Startup/*.s)

CORE_OBJS := $(patsubst Core/Src/%.c,$(OBJ_DIR)/%.o,$(CORE_SOURCES))
HAL_OBJS  := $(patsubst Drivers/STM32F4xx_HAL_Driver/Src/%.c,$(OBJ_DIR)/%.o,$(HAL_SOURCES))
ASM_OBJS  := $(patsubst Core/Startup/%.s,$(OBJ_DIR)/%.o,$(ASM_SOURCES))
OBJECTS   := $(CORE_OBJS) $(HAL_OBJS) $(ASM_OBJS)
DEPS      := $(OBJECTS:.o=.d)

.PHONY: all both clean

all: $(BUILD_DIR)/$(TARGET).elf $(BUILD_DIR)/$(TARGET).hex $(BUILD_DIR)/$(TARGET).bin
	$(SIZE) $(BUILD_DIR)/$(TARGET).elf

both:
	$(MAKE) VARIANT=2s
	$(MAKE) VARIANT=4s
	@echo "2 s image : build/$(TARGET).hex"
	@echo "4 s image : build4s/$(TARGET).hex"

$(OBJ_DIR)/%.o: Core/Src/%.c | $(OBJ_DIR)
	$(CC) -c $(CFLAGS) -Wa,-a,-ad,-alms=$(OBJ_DIR)/$(notdir $(<:.c=.lst)) $< -o $@

$(OBJ_DIR)/%.o: Drivers/STM32F4xx_HAL_Driver/Src/%.c | $(OBJ_DIR)
	$(CC) -c $(HAL_CFLAGS) -Wa,-a,-ad,-alms=$(OBJ_DIR)/$(notdir $(<:.c=.lst)) $< -o $@

$(OBJ_DIR)/%.o: Core/Startup/%.s | $(OBJ_DIR)
	$(AS) -c $(ASFLAGS) $< -o $@

$(BUILD_DIR)/$(TARGET).elf: $(OBJECTS) $(LDSCRIPT) | $(BUILD_DIR)
	$(CC) $(OBJECTS) $(LDFLAGS) -o $@

$(BUILD_DIR)/%.hex: $(BUILD_DIR)/%.elf
	$(OBJCOPY) -O ihex $< $@

$(BUILD_DIR)/%.bin: $(BUILD_DIR)/%.elf
	$(OBJCOPY) -O binary -S $< $@

$(BUILD_DIR) $(OBJ_DIR):
	@mkdir -p $@

clean:
	@rm -rf build build4s

-include $(DEPS)
