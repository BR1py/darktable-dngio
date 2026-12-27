find_package(Python3 REQUIRED COMPONENTS Interpreter)
find_program(DNGIO_EXIFTOOL NAMES exiftool REQUIRED)
set(DNGIO_FIXTURE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/fixtures" CACHE PATH
    "Directory containing the dngio test fixtures")

set(dngio_command ${CMAKE_COMMAND} -E env
  "DARKTABLE_CLI=$<TARGET_FILE:darktable-cli>"
  "DNGIO_FIXTURE_DIR=${DNGIO_FIXTURE_DIR}"
  "EXIFTOOL=${DNGIO_EXIFTOOL}"
  "${Python3_EXECUTABLE}")

add_test(NAME dngio.import
  COMMAND ${dngio_command} "${CMAKE_CURRENT_SOURCE_DIR}/test_import.py" -v)
set_tests_properties(dngio.import PROPERTIES LABELS "dngio;integration" TIMEOUT 1200 PROCESSORS 2)

if(NOT USE_DNGIO)
  return()
endif()

set(dngio_cases xtrans_roundtrip xmp_mask_sidecar)
if(IS_DIRECTORY "${DNGIO_FIXTURE_DIR}")
  list(APPEND dngio_cases fixture_privacy import_fixtures lossless_roundtrip camera_raw_conversion
    preview_and_threading compression_and_versions crop_and_xmp reject_invalid_exports
    import_to_catalog cloned_xmp_brightness cli_output_paths)
else()
  message(STATUS "DNG fixture tests require -DDNGIO_FIXTURE_DIR=<path>")
endif()

foreach(case IN LISTS dngio_cases)
  add_test(NAME dngio.${case}
    COMMAND ${dngio_command} "${CMAKE_CURRENT_SOURCE_DIR}/test_dng.py" "DngTests.test_${case}" -v)
  set_tests_properties(dngio.${case} PROPERTIES LABELS "dngio;integration" TIMEOUT 1200 PROCESSORS 2)
endforeach()
