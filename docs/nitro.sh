#!/usr/bin/env bash

# Auto-elevate to root when script not execute with root privilege
if [ "$EUID" -ne 0 ]; then
		echo ":: WARNING: DAMX need root privilege. Asking for sudo..."
  		exec sudo "$0" "$@"
  		exit
fi

# Path Sysfs
EPP_PATH="/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference"
EPP_PATH_ALT="/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"
PROFILE_PATH="/sys/firmware/acpi/platform_profile"
FAN_PATH="/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense/fan_speed"
BATTERY_PATH="/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense/battery_limiter"
USB_PATH="/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense/usb_charging"
BACKLIGHT_PATH="/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense/backlight_timeout"
AC_PATH="/sys/class/power_supply/ACAD/online"
BAT_CAPACITY_PATH="/sys/class/power_supply/BAT1/capacity"
BAT_STATUS_PATH="/sys/class/power_supply/BAT1/status"

# Utility Functions
show_status() {
		FAN_SPEED=$(cat "$FAN_PATH")
		PROFILE=$(cat "$PROFILE_PATH")
		CPU_EPP=$(cat "$EPP_PATH_ALT")
		USB_RAW=$(cat "$USB_PATH")
		BACKLIGHT_RAW=$(cat "$BACKLIGHT_PATH")
		IS_AC_PLUGGED=$(cat "$AC_PATH")
		BAT_RAW=$(cat "$BATTERY_PATH")
		BAT_CAPACITY=$(cat "$BAT_CAPACITY_PATH")
		BAT_CHARGE_STATUS=$(cat "$BAT_STATUS_PATH")

		# Read AC power adapter
		if [ "$IS_AC_PLUGGED" = "1" ]; then
				POWER_STATUS="Plugged In"
		else
				POWER_STATUS="On Battery"
		fi

		# Battery info
		BAT_LEVEL="${BAT_CAPACITY}% [${BAT_CHARGE_STATUS}]"

		# Battery limiter status -- Translation
		if [ "$BAT_RAW" = "1" ]; then
				BAT_LIMITER="Active (Hold 80%)"
		else
				BAT_LIMITER="Disabled"
		fi

		# USB charging status -- Translation
		case "$USB_RAW" in
				0)  USB_STATUS="Disabled" ;;
				10) USB_STATUS="Active (Until Battery 10%)" ;;
				20) USB_STATUS="Active (Until Battery 20%)" ;;
				30) USB_STATUS="Active (Until Battery 30%)" ;;
				*)  USB_STATUS="Unknown ($USB_RAW)" ;;
		esac

		# Keyboard backight timeout status -- Translation
		if [ "$BACKLIGHT_RAW" = "0" ]; then
				BACKLIGHT_STATUS="Disabled"
		else
				BACKLIGHT_STATUS="Enabled (30s)"
		fi

		echo "╭─────────────────────────────────────────────╮"
		echo "│             ACER NITRO UTILITY              │"
		echo "╰─────────────────────────────────────────────╯"
		echo "  󰈐  Fan Speed         :  $FAN_SPEED (CPU,GPU)"
		echo "  󱐋  Power Profile     :  $PROFILE"
		echo "  󰻠  CPU EPP Mode      :  $CPU_EPP"
		echo ""
		echo "  󱐥  Power Source      :  $POWER_STATUS"
		echo "  󱊢  Battery Level     :  $BAT_LEVEL"
		echo ""
		echo "  󱈏  Battery Limiter   :  $BAT_LIMITER"
		echo "    USB Charging      :  $USB_STATUS"
		echo "    Backlight Timeout :  $BACKLIGHT_STATUS"
		echo ""
}

# Fan speed menu
fan_speed_menu() {
		while true; do
				clear
				show_status
		
				echo "╭─────────────────────────────────────────────╮"
				echo "│                 Fan Speed                   │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  1.  Auto                                   │"
				echo "│  2.  10 %                                   │"
				echo "│  3.  20 %                                   │"
				echo "│  4.  30 %                                   │"
				echo "│  5.  40 %                                   │"
				echo "│  6.  50 %                                   │"
				echo "│  7.  60 %                                   │"
				echo "│  8.  70 %                                   │"
				echo "│  9.  80 %                                   │"
				echo "│  10. 90 %                                   │"
				echo "│  11. 100 %                                  │"
				echo "│  12. Custom                                 │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  0.  BACK                                   │"
				echo "╰─────────────────────────────────────────────╯"
				echo ""
				read -rp "SELECT : " choice

				case "$choice" in
						1)  echo "0,0"     | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  AUTO" ;;
						2)  echo "10,10"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  10 %" ;;
						3)  echo "20,20"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  20 %" ;;
						4)  echo "30,30"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  30 %" ;;
						5)  echo "40,40"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  40 %" ;;
						6)  echo "50,50"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  50 %" ;;
						7)  echo "60,60"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  60 %" ;;
						8)  echo "70,70"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  70 %" ;;
						9)  echo "80,80"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  80 %" ;;
						10) echo "90,90"   | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  90 %" ;;
						11) echo "100,100" | sudo tee "$FAN_PATH" > /dev/null && echo -e "\n:: FAN  100 %" ;;
						12) echo ""
								read -rp "CPU FAN SPEED (0-100) : " CPU
								read -rp "GPU FAN SPEED (0-100) : " GPU
								if [[ "$CPU" =~ ^[0-9]+$ ]] && [[ "$GPU" =~ ^[0-9]+$ ]] && [ "$CPU" -le 100 ] && [ "$GPU" -le 100 ]; then
										echo "$CPU,$GPU" | sudo tee "$FAN_PATH" > /dev/null
										echo -e "\n:: FAN  CPU = ${CPU}%"
										echo "           GPU = ${GPU}%"
								else
										echo -e "\n:: WARNING: Invalid input. Use numbers between 0-100."
								fi
						;;
						0)  break ;;
						*)  echo -e "\n:: ERROR: Invalid choice." ;;
				esac
				sleep 1
		done
}

# Power profile menu
power_profile_menu() {
		while true; do
				clear
				show_status

				echo "╭─────────────────────────────────────────────╮"
				echo "│                Power Profile                │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  1. Quiet                                   │"
				echo "│  2. Balanced Power                          │"
				echo "│  3. Balanced Performance                    │"
				echo "│  4. Performance                             │"
				echo "├─────────────────────────────────────────────│"
				echo "│  0. BACK                                    │"
				echo "╰─────────────────────────────────────────────╯"
				echo ""
				read -rp "SELECT : " choice

				case "$choice" in
						1)  echo "quiet" | sudo tee "$PROFILE_PATH" > /dev/null
							echo "power" | sudo tee $EPP_PATH > /dev/null
							echo -e "\n:: Profile  Quiet" ;;
						2)  echo "balanced" | sudo tee "$PROFILE_PATH" > /dev/null
							echo "balance_power" | sudo tee $EPP_PATH > /dev/null
							echo -e "\n:: Profile  Balanced-Power" ;;
						3)  echo "balanced-performance" | sudo tee "$PROFILE_PATH" > /dev/null
							echo "balance_performance" | sudo tee $EPP_PATH > /dev/null
							echo -e "\n:: Profile  Balanced-Performance" ;;
						4)  echo "balanced-performance" | sudo tee "$PROFILE_PATH" > /dev/null
							echo "performance" | sudo tee $EPP_PATH > /dev/null
							echo -e "\n:: Profile  Performance" ;;
						0) break ;;
						*) echo -e "\n:: ERROR: Invalid choice." ;;
				esac
				sleep 1
		done
}

# Battery limiter status
battery_limiter_menu() {
		while true; do
				clear
				show_status

				echo "╭─────────────────────────────────────────────╮"
				echo "│               Battery Limiter               │"
				echo "├─────────────────────────────────────────────┤"
				echo "│ 1. Activate                                 │"
				echo "│ 2. Disable                                  │"
				echo "├─────────────────────────────────────────────┤"
				echo "│ 0. BACK                                     │"
				echo "╰─────────────────────────────────────────────╯"
				echo ""
				read -rp "SELECT : " choice

				case "$choice" in
						1) echo "1" | sudo tee "$BATTERY_PATH" > /dev/null && echo -e "\n:: Battery Limiter  Active" ;;
						2) echo "0" | sudo tee "$BATTERY_PATH" > /dev/null && echo -e "\n:: Battery Limiter  Disabled" ;;
						0) break ;;
						*) echo -e "\n:: ERROR: Invalid choice." ;;
				esac
				sleep 1
		done
}

# USB charging menu
usb_charging_menu() {
		while true; do
				clear
				show_status

				echo "╭─────────────────────────────────────────────╮"
				echo "│                USB Charging                 │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  1. Disable                                 │"
				echo "│  2. Charge until battery down to 10%        │"
				echo "│  3. Charge until battery down to 20%        │"
				echo "│  4. Charge until battery down to 30%        │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  0. BACK                                    │"
				echo "╰─────────────────────────────────────────────╯"
				echo ""
				read -rp "SELECT : " choice
        
				case "$choice" in
						1) echo "0"  | sudo tee "$USB_PATH" > /dev/null && echo -e "\n:: USB Charging  Disabled" ;;
						2) echo "10" | sudo tee "$USB_PATH" > /dev/null && echo -e "\n:: USB Charging  Active (Until 10%)" ;;
						3) echo "20" | sudo tee "$USB_PATH" > /dev/null && echo -e "\n:: USB Charging  Active (Until 20%)" ;;
						4) echo "30" | sudo tee "$USB_PATH" > /dev/null && echo -e "\n:: USB Charging  Active (Until 30%)" ;;
						0) break ;;
						*) echo -e "\n:: ERROR: Invalid choice." ;;
				esac
				sleep 1
		done
}

# Keyboard backlight menu
backlight_menu() {
		while true; do
				clear
				show_status
				
				echo "╭─────────────────────────────────────────────╮"
				echo "│          Keyboard Backlight Timeout         │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  1. Enabled                                 │"
				echo "│  2. Disable                                 │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  0. BACK                                    │"
				echo "╰─────────────────────────────────────────────╯"
				echo ""
				read -rp "SELECT : " choice
				
				case "$choice" in
						1) echo "1" | sudo tee "$BACKLIGHT_PATH" > /dev/null && echo -e "\n:: Backlight Timeout  Enabled" ;;
						2) echo "0" | sudo tee "$BACKLIGHT_PATH" > /dev/null && echo -e "\n:: Backlight Timeout  Disabled" ;;
						0) break ;;
						*) echo -e "\n:: ERROR: Invalid choice." ;;
				esac
				sleep 1
		done
}

# Main menu
main_menu() {
		while true; do
				clear
				show_status
				
				echo "╭─────────────────────────────────────────────╮"
				echo "│                  Main Menu                  │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  1. Fan Speed                               │"
				echo "│  2. Performance Profile                     │"
				echo "│  3. Battery Limiter                         │"
				echo "│  4. USB Charging                            │"
				echo "│  5. Keyboard Backlight Timeout              │"
				echo "│  6. Refresh Status                          │"
				echo "├─────────────────────────────────────────────┤"
				echo "│  0. EXIT                                    │"
				echo "╰─────────────────────────────────────────────╯"
				echo ""
				read -rp "SELECT : " choice

				case "$choice" in
						1) fan_speed_menu ;;
						2) power_profile_menu ;;
						3) battery_limiter_menu ;;
						4) usb_charging_menu ;;
						5) backlight_menu ;;
						6) ;;
						0) exit 0 ;;
						*) echo -e "\n:: ERROR: Invalid choice." ; sleep 1 ;;
				esac
		done
}

# Entry point
if [ ! -f "$FAN_PATH" ]; then
		echo ""
		echo ":: ERROR : Linuwu_sense driver is inactive."
		echo "   RUN   : sudo modprobe linuwu_sense"
		echo ""
		exit 1
fi

main_menu
