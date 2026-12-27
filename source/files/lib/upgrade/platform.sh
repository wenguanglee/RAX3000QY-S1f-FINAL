. /lib/functions.sh

RAMFS_COPY_BIN='fw_printenv fw_setenv sha256sum'
RAMFS_COPY_DATA='/etc/fw_env.config /var/lock/fw_printenv.lock'

CMCC_MEMBER_LEN=""
CMCC_MEMBER_MAGIC=""
CMCC_SYSFS_VALUE=""
# Test-injectable roots; defaults are the real RAM-stage paths.
CMCC_SYS_ROOT="${CMCC_SYS_ROOT:-/sys}"
CMCC_PROC_ROOT="${CMCC_PROC_ROOT:-/proc}"
CMCC_ETC_ROOT="${CMCC_ETC_ROOT:-/etc}"
CMCC_TMP_ROOT="${CMCC_TMP_ROOT:-/tmp}"
CMCC_SYS_UPGRADE="${CMCC_SYS_UPGRADE:-/sbin/sysupgrade}"

# Stream one tar member through a bounded pipeline. The only temporary file is
# a few bytes of result; the full member never enters a shell variable or disk.
# Both the tar producer and the consumer must succeed.
cmcc_rax3000q_member_info() {
	local tar_file="$1"
	local member="$2"
	local info="$CMCC_TMP_ROOT/cmcc_rax3000q.info.$$"
	local pf=0 prc=0 crc

	rm -f "$info"
	: > "$info" || return 1
	set -o pipefail 2>/dev/null && pf=1
	if tar xf "$tar_file" "$member" -O 2>/dev/null | {
		local magic rest
		magic="$(dd bs=4 count=1 2>/dev/null | hexdump -v -n 4 -e '1/1 "%02x"')"
		rest="$(wc -c)"
		[ "${#magic}" -eq 8 ] || exit 1
		printf '%s %s\n' "$magic" "$((rest + 4))" > "$info"
	}; then
		prc=0
	else
		prc=$?
	fi
	[ "$pf" = "1" ] && set +o pipefail
	[ "$prc" -eq 0 ] || {
		rm -f "$info"
		return 1
	}
	read -r CMCC_MEMBER_MAGIC CMCC_MEMBER_LEN < "$info" || {
		rm -f "$info"
		return 1
	}
	rm -f "$info"
	[ "${#CMCC_MEMBER_MAGIC}" -eq 8 ] || return 1
	case "$CMCC_MEMBER_LEN" in
		''|*[!0-9]*) return 1;;
	esac
	[ "$CMCC_MEMBER_LEN" -gt 0 ] || return 1
	return 0
}

# Read a decimal sysfs value. All sysfs integers used below are decimal unless
# explicitly parsed from $CMCC_PROC_ROOT/mtd as hexadecimal.
cmcc_rax3000q_sysfs() {
	local f="$1"
	local v=""
	[ -r "$f" ] || return 1
	read -r v < "$f" || return 1
	[ -n "$v" ] || return 1
	CMCC_SYSFS_VALUE="$v"
	return 0
}

cmcc_rax3000q_sysfs_num() {
	cmcc_rax3000q_sysfs "$1" || return 1
	case "$CMCC_SYSFS_VALUE" in
		''|*[!0-9]*) return 1;;
	esac
	return 0
}

# Normal-root only. The RAM stage does not carry fwtool/jsonfilter/uci.
cmcc_rax3000q_check_metadata() {
	local img="$1"
	local meta="$CMCC_TMP_ROOT/cmcc_rax3000q.meta.$$"
	local devcompat imagecompat devs found=0 k dev

	command -v fwtool >/dev/null 2>&1 || return 1
	command -v jsonfilter >/dev/null 2>&1 || return 1
	rm -f "$meta"
	fwtool -q -i "$meta" "$img" 2>/dev/null || {
		rm -f "$meta"
		return 1
	}
	imagecompat="$(jsonfilter -i "$meta" -e '@.compat_version' 2>/dev/null)"
	devs="$(jsonfilter -i "$meta" -e '@.supported_devices' 2>/dev/null)"
	case "$devs" in
		*'"cmcc,rax3000q"'*) found=1;;
		*) found=0;;
	esac
	[ "$found" = "1" ] || {
		rm -f "$meta"
		return 1
	}
	[ -n "$imagecompat" ] || imagecompat="1.0"
	devcompat="$(uci -q get system.@system[0].compat_version 2>/dev/null)"
	[ -n "$devcompat" ] || devcompat="1.0"
	[ "${devcompat%.*}" = "${imagecompat%.*}" ] || {
		rm -f "$meta"
		return 1
	}
	[ "${devcompat#*.}" = "${imagecompat#*.}" ] || [ "$SAVE_CONFIG" != "1" ] || {
		rm -f "$meta"
		return 1
	}
	rm -f "$meta"
	return 0
}

# Read-only live layout check. It uses only /proc, /sys and the declared root
# paths, and does not require any host-only file in the RAM stage.
cmcc_rax3000q_layout_check() {
	local kernel_length="$1"
	local root_length="$2"
	local mtd_line mtd_hex mtd_size erase bad total_pebs
	local devmtd leb avail total reserved badpeb volcount romode minio
	local d id name type corrupt upd align reserved_ebs usable_eb
	local k_res=0 r_res=0 d_res=0 k_ueb=0 r_ueb=0
	local kernel_lebs root_lebs data_min reclaim free need count=0

	# $CMCC_PROC_ROOT/mtd line format: "mtd15: 06e00000 00020000 \"rootfs\"".
	# The size and erasesize fields are hexadecimal; all /sys values are decimal.
	mtd_line="$(grep -E '^mtd[0-9]+:[[:space:]]+[0-9a-fA-F]+[[:space:]]+[0-9a-fA-F]+[[:space:]]+"rootfs"$' "$CMCC_PROC_ROOT/mtd" 2>/dev/null)"
	[ -n "$mtd_line" ] || return 1
	[ "$(printf '%s\n' "$mtd_line" | wc -l)" = "1" ] || return 1
	case "$mtd_line" in
		mtd15:*) ;;
		*) return 1;;
	esac
	set -- $mtd_line
	mtd_hex="${2#0x}"
	mtd_size=$((0x$mtd_hex))
	[ "$mtd_size" = "115343360" ] || return 1

	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/mtd/mtd15/erasesize" || return 1
	erase="$CMCC_SYSFS_VALUE"
	[ "$erase" = "131072" ] || return 1
	total_pebs=$((mtd_size / erase))

	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/mtd/mtd15/bad_blocks" || return 1
	bad="$CMCC_SYSFS_VALUE"

	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/mtd_num" || return 1
	devmtd="$CMCC_SYSFS_VALUE"
	[ "$devmtd" = "15" ] || return 1

	# Real 5.4.164 ABI: device eraseblock_size prints ubi->leb_size.
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/eraseblock_size" || return 1
	leb="$CMCC_SYSFS_VALUE"
	[ "$leb" = "126976" ] || return 1

	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/avail_eraseblocks" || return 1
	avail="$CMCC_SYSFS_VALUE"
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/total_eraseblocks" || return 1
	total="$CMCC_SYSFS_VALUE"
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/reserved_for_bad" || return 1
	reserved="$CMCC_SYSFS_VALUE"
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/bad_peb_count" || return 1
	badpeb="$CMCC_SYSFS_VALUE"
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/volumes_count" || return 1
	volcount="$CMCC_SYSFS_VALUE"
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/ro_mode" || return 1
	romode="$CMCC_SYSFS_VALUE"
	cmcc_rax3000q_sysfs_num "$CMCC_SYS_ROOT/class/ubi/ubi0/min_io_size" || return 1
	minio="$CMCC_SYSFS_VALUE"

	[ "$minio" = "2048" ] || return 1
	[ "$romode" = "0" ] || return 1
	[ "$volcount" = "3" ] || return 1
	[ "$total" -gt 0 ] && [ "$avail" -ge 0 ] && [ "$avail" -le "$total" ] || return 1
	[ "$badpeb" -ge 0 ] && [ "$badpeb" -le "$total_pebs" ] || return 1
	[ "$bad" -ge 0 ] && [ "$bad" -le "$badpeb" ] || return 1
	[ "$((total + badpeb))" -eq "$total_pebs" ] || return 1
	[ "$reserved" -ge 0 ] && [ "$reserved" -le "$total_pebs" ] || return 1

	# Exact token match: root=/dev/ubiblock0_10 must not satisfy ubiblock0_1.
	grep -qE '(^|[[:space:]])root=/dev/ubiblock0_1([[:space:]]|$)' "$CMCC_PROC_ROOT/cmdline" 2>/dev/null || return 1

	# Volume names come from the ubi0_N directory suffix; the 5.4.164 ABI has
	# no vol_id/read_only files.
	for d in "$CMCC_SYS_ROOT"/class/ubi/ubi0/ubi0_*; do
		[ -d "$d" ] || continue
		case "$d" in
			*/ubi0_0|*/ubi0_1|*/ubi0_2) count=$((count + 1));;
			*) return 1;;
		esac
	done
	[ "$count" = "3" ] || return 1

	for id in 0 1 2; do
		d="$CMCC_SYS_ROOT/class/ubi/ubi0/ubi0_$id"
		case "$id" in
			0) name="kernel"; type="dynamic";;
			1) name="rootfs"; type="dynamic";;
			2) name="rootfs_data"; type="dynamic";;
		esac
		cmcc_rax3000q_sysfs "$d/name" || return 1
		[ "$CMCC_SYSFS_VALUE" = "$name" ] || return 1
		cmcc_rax3000q_sysfs "$d/type" || return 1
		[ "$CMCC_SYSFS_VALUE" = "$type" ] || return 1
		cmcc_rax3000q_sysfs_num "$d/alignment" || return 1
		[ "$CMCC_SYSFS_VALUE" = "1" ] || return 1
		cmcc_rax3000q_sysfs_num "$d/usable_eb_size" || return 1
		usable_eb="$CMCC_SYSFS_VALUE"
		[ "$usable_eb" = "$leb" ] || return 1
		cmcc_rax3000q_sysfs_num "$d/corrupted" || return 1
		corrupt="$CMCC_SYSFS_VALUE"
		[ "$corrupt" = "0" ] || return 1
		cmcc_rax3000q_sysfs_num "$d/upd_marker" || return 1
		upd="$CMCC_SYSFS_VALUE"
		[ "$upd" = "0" ] || return 1
		cmcc_rax3000q_sysfs_num "$d/reserved_ebs" || return 1
		reserved_ebs="$CMCC_SYSFS_VALUE"
		[ "$reserved_ebs" -gt 0 ] || return 1
		case "$id" in
			0) k_res="$reserved_ebs"; k_ueb="$usable_eb";;
			1) r_res="$reserved_ebs"; r_ueb="$usable_eb";;
			2) d_res="$reserved_ebs";;
		esac
	done

	kernel_lebs=$(((kernel_length + k_ueb - 1) / k_ueb))
	root_lebs=$(((root_length + r_ueb - 1) / r_ueb))
	[ "$kernel_lebs" -gt 0 ] && [ "$root_lebs" -gt 0 ] || return 1

	# R152: preserve the S1f geometry and enumerate only the historical
	# layout and both R150 projections. The third volume gets the remainder.
	[ "$total" = 880 ] && [ "$badpeb" = 0 ] && [ "$reserved" = 20 ] || return 1
	[ "$avail" = 0 ] || return 1
	case "$k_res:$r_res:$d_res" in
		28:116:712|28:83:745|28:87:741) ;;
		*) command -v v >/dev/null 2>&1 && v "R160: unsupported live volumes $k_res/$r_res/$d_res"; return 1 ;;
	esac
	# Reject targets that would re-create an unrecognised layout.
	case "$kernel_lebs:$root_lebs" in
		28:116|28:83|28:87) ;;
		*) command -v v >/dev/null 2>&1 && v "R160: unsupported target blocks $kernel_lebs/$root_lebs"; return 1 ;;
	esac
	data_min=712
	# Removing the three existing volumes returns their PEBs to avail_pebs.
	reclaim=$((k_res + r_res + d_res))
	free=$((avail + reclaim))
	need=$((kernel_lebs + root_lebs + data_min))
	[ "$free" -ge "$need" ] || return 1
	# rootfs_data uses the remaining capacity.
	return 0
}

# Normal-root only backup policy check. The RAM stage must not depend on the
# host /etc or /sbin after pivot_root.
cmcc_rax3000q_backup_policy_check() {
	local tmpavail
	[ -x "$CMCC_SYS_UPGRADE" ] || return 1
	[ -r "$CMCC_ETC_ROOT/sysupgrade.conf" ] || return 1
	if grep -qE '^[[:space:]]*/(lib/upgrade|usr/lib/rpcd/iwinfo|usr/lib/libiwinfo|www/luci-static/resources/network)' "$CMCC_ETC_ROOT/sysupgrade.conf"; then
		return 1
	fi
	tmpavail="$(df -k "$CMCC_TMP_ROOT" 2>/dev/null | awk 'NR==2{print $4}')"
	[ -n "$tmpavail" ] && [ "$tmpavail" -ge 1024 ] || return 1
	return 0
}

# R49: offline review candidate. Only explicit clean installs.
cmcc49_empty() {
    [ ! -e "$1" ] && [ ! -L "$1" ]
}

cmcc49_digest() {
    local result
    [ -f "$1" ] && [ ! -L "$1" ] && [ -s "$1" ] || return 1
    result="$(sha256sum < "$1")" || return 1
    result="${result%% *}"
    [ "${#result}" = 64 ] || return 1
    case "$result" in *[!0-9a-f]*) return 1;; esac
    printf '%s\n' "$result"
}

cmcc49_normal() {
    [ "${SAVE_CONFIG:-x}" = 0 ] && [ "${FORCE:-x}" = 0 ] &&
    [ "${INTERACTIVE:-x}" = 0 ] && [ -z "${CONF_IMAGE:-}" ] &&
    [ -z "${FAILSAFE:-}" ] && [ -z "${UPGRADE_BACKUP:-}" ] &&
    cmcc49_empty "$CMCC_TMP_ROOT/sysupgrade.tgz"
}

cmcc49_ram() {
    local digest
    [ "${CMCC49_MODE:-}" = clean ] && [ -z "${UPGRADE_BACKUP:-}" ] || return 1
    cmcc49_empty "$CMCC_TMP_ROOT/sysupgrade.tgz" || return 1
    digest="$(cmcc49_digest "$1")" || return 1
    [ "$digest" = "${CMCC49_SHA:-}" ]
}

cmcc88_archive() {
    local n
    [ -f "$1" ] && [ ! -L "$1" ] && [ -s "$1" ] || return 1
    n="$(wc -c < "$1")" || return 1
    [ "$n" -le 2097152 ] || return 1
    tar tzf "$1" >/dev/null || return 1
    cmcc49_digest "$1"
}
cmcc88_ram() {
    local sum
    case "$CMCC49_MODE" in
        clean) cmcc49_ram "$1" ;;
        keep)
            [ "$UPGRADE_BACKUP" = /tmp/sysupgrade.tgz ] || return 1
            sum="$(cmcc49_digest "$1")" || return 1
            [ "$sum" = "$CMCC49_SHA" ] || return 1
            sum="$(cmcc88_archive "$UPGRADE_BACKUP")" || return 1
            [ "$sum" = "$CMCC88_SHA" ] ;;
        *) return 1 ;;
    esac
}
cmcc88_store() {
    local dir=/tmp/cmcc88.restore rc=1 sum
    [ "$CMCC49_MODE" = keep ] || return 1
    [ "$UPGRADE_BACKUP" = /tmp/sysupgrade.tgz ] || return 1
    [ "$(nand_find_volume ubi0 rootfs_data)" = ubi0_2 ] || return 1
    [ "$BACKUP_FILE" = sysupgrade.tgz ] || return 1
    mkdir -m 700 "$dir" || return 1
    if ! mount -t ubifs /dev/ubi0_2 "$dir"; then
        rmdir "$dir"
        return 1
    fi
    if cmcc49_empty "$dir/sysupgrade.tgz" &&
       cmcc49_empty "$dir/.cmcc88.tmp" &&
       (umask 077; cp "$UPGRADE_BACKUP" "$dir/.cmcc88.tmp") &&
       chmod 600 "$dir/.cmcc88.tmp" &&
       sum="$(cmcc49_digest "$dir/.cmcc88.tmp")" &&
       [ "$sum" = "$CMCC88_SHA" ] &&
       mv "$dir/.cmcc88.tmp" "$dir/sysupgrade.tgz" &&
       sync &&
       sum="$(cmcc49_digest "$dir/sysupgrade.tgz")" &&
       [ "$sum" = "$CMCC88_SHA" ]; then
        rc=0
    fi
    umount "$dir" || return 1
    rmdir "$dir" || return 1
    return "$rc"
}

platform_check_image() {
	local board=$(board_name)
	case $board in
		cmcc,rax3000q)
			CI_UBIPART=rootfs

			# LuCI validates before the user chooses the final mode.
			: # retain validator decisions from other checks
			case "$(identify "$1")" in
				ubi|ubifs)
					v "Factory UBI image is not a sysupgrade-compatible image for cmcc,rax3000q."
					return 1
					;;
			esac

			nand_do_platform_check "cmcc_rax3000q" "$1" || return $?
			cmcc_rax3000q_check_metadata "$1" || {
				v "Invalid sysupgrade metadata for cmcc,rax3000q."
				return 1
			}

			local board_dir="sysupgrade-cmcc_rax3000q"
			local dirs="$(tar tf "$1" 2>/dev/null | sed -n 's#/$##p' | grep '^sysupgrade-' || true)"
			[ "$dirs" = "$board_dir" ] || {
				v "Invalid sysupgrade tar layout."
				return 1
			}
			local member_count="$(tar tf "$1" 2>/dev/null | grep -c "^$board_dir/[^/][^/]*$")"
			[ "$member_count" = "3" ] || {
				v "Invalid sysupgrade member count."
				return 1
			}
			local m member_seen
			for m in CONTROL kernel root; do
				member_seen="$(tar tf "$1" 2>/dev/null | grep -c "^$board_dir/$m$")"
				[ "$member_seen" = "1" ] || {
					v "Invalid sysupgrade member: $m"
					return 1
				}
			done

			local control="$(tar xf "$1" "$board_dir/CONTROL" -O 2>/dev/null | tr -d '\r\n')"
			[ "$control" = "BOARD=cmcc_rax3000q" ] || {
				v "Invalid sysupgrade CONTROL."
				return 1
			}

			cmcc_rax3000q_member_info "$1" "$board_dir/kernel" || {
				v "Invalid sysupgrade kernel member."
				return 1
			}
			local kernel_length="$CMCC_MEMBER_LEN"
			[ "$CMCC_MEMBER_MAGIC" = "d00dfeed" ] || {
				v "Invalid sysupgrade kernel type."
				return 1
			}
			cmcc_rax3000q_member_info "$1" "$board_dir/root" || {
				v "Invalid sysupgrade root member."
				return 1
			}
			local root_length="$CMCC_MEMBER_LEN"
			[ "$CMCC_MEMBER_MAGIC" = "68737173" ] || {
				v "Invalid sysupgrade root type."
				return 1
			}

			cmcc_rax3000q_layout_check "$kernel_length" "$root_length" || {
				v "Unexpected live UBI layout; refusing cmcc,rax3000q upgrade."
				return 1
			}
			# R160: reject a keep request before starting a destructive upgrade.
			if [ "${SAVE_CONFIG:-0}" = 1 ]; then
				local cfg
				for cfg in network wireless; do
					[ -s "$CMCC_ETC_ROOT/config/$cfg" ] || {
						v "R160: missing or empty config/$cfg; refusing keep upgrade."
						return 1
					}
				done
			fi
			cmcc_rax3000q_backup_policy_check || {
				v "Backup policy check failed; refusing cmcc,rax3000q upgrade."
				return 1
			}
			return 0
			;;
		redmi,ax3000|\
		xiaomi,cr881x)
			mi_dualboot_check_image "$1"
			return $?
			;;
		*)
			v "Sysupgrade is not supported on your board($board) yet."
			return 1
			;;
	esac
}

platform_do_upgrade() {
	local board=$(board_name)
	case $board in
		cmcc,rax3000q)
			CI_UBIPART=rootfs
			cmcc88_ram "$1" || exit 1
			local board_dir="sysupgrade-cmcc_rax3000q"
			cmcc_rax3000q_member_info "$1" "$board_dir/kernel" || exit 1
			local kernel_length="$CMCC_MEMBER_LEN"
			[ "$CMCC_MEMBER_MAGIC" = d00dfeed ] || exit 1
			cmcc_rax3000q_member_info "$1" "$board_dir/root" || exit 1
			local root_length="$CMCC_MEMBER_LEN"
			cmcc_rax3000q_layout_check "$kernel_length" "$root_length" || {
				v "Layout recheck failed; abort before destructive upgrade."
				exit 1
			}
			[ "$CMCC_MEMBER_MAGIC" = 68737173 ] || exit 1
			[ -z "$(find_mtd_index kernel)" ] || exit 1
			[ "$(nand_find_ubi rootfs)" = ubi0 ] || exit 1
			cmcc88_ram "$1" || exit 1
			CMCC49_STRICT=1
			nand_upgrade_tar "$1" "$kernel_length" "$root_length" || exit 1
			;;
		redmi,ax3000|\
		xiaomi,cr881x)
			mi_dualboot_do_upgrade "$1"
			;;
		*)
			default_do_upgrade "$1"
			;;
	esac
}
