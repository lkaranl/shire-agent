#!/bin/sh
# Wrapper para smartctl no Scrutiny:
# 1. Evita overflow de uint64 -> int64 em lba_min/lba_max (firmware HDFED3.4 do SSD P3-128).
# 2. Corrige temperature.current usando o RAW_VALUE real do atributo SMART 194 (Temperature_Celsius),
#    pois o SCT do firmware HDFED3.4 reporta temperatura com offset negativo (-160C).
REAL_SMARTCTL="/usr/sbin/smartctl"
OUT="$("$REAL_SMARTCTL" "$@")"
RC=$?
case " $* " in
  *" --json "*)
    printf '%s\n' "$OUT" | /usr/bin/awk '
      {
        lines[NR] = $0
        if ($0 ~ /"id"[[:space:]]*:[[:space:]]*194[,[:space:]]*$/) {
          in_194 = 1
          in_raw = 0
        } else if (in_194 && $0 ~ /"id"[[:space:]]*:/) {
          in_194 = 0
          in_raw = 0
        } else if (in_194 && $0 ~ /"raw"[[:space:]]*:/) {
          in_raw = 1
        } else if (in_raw && match($0, /"value"[[:space:]]*:[[:space:]]*[0-9]+/)) {
          s = substr($0, RSTART, RLENGTH)
          sub(/.*:[[:space:]]*/, "", s)
          real_temp = s
          in_194 = 0
          in_raw = 0
        }
      }
      END {
        in_temp_block = 0
        for (i = 1; i <= NR; i++) {
          line = lines[i]
          # Corrige overflow uint64 em lba_min/lba_max (compativel com mawk sem {m,n})
          if (line ~ /"lba_(min|max)"[[:space:]]*:[[:space:]]*[0-9]+/) {
            sub(/:[[:space:]]*[0-9]+/, ": 0", line)
          }
          # Substitui temperature.current negativo pelo atributo SMART 194 real
          if (line ~ /"temperature"[[:space:]]*:[[:space:]]*\{/) {
            in_temp_block = 1
          } else if (in_temp_block && real_temp != "" && line ~ /"current"[[:space:]]*:[[:space:]]*-[0-9]+/) {
            sub(/-[0-9]+/, real_temp, line)
            in_temp_block = 0
          } else if (in_temp_block && line ~ /\}/) {
            in_temp_block = 0
          }
          print line
        }
      }
    '
    ;;
  *)
    printf '%s\n' "$OUT"
    ;;
esac
exit $RC
