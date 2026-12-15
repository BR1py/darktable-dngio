set(CMAKE_GET_RUNTIME_DEPENDENCIES_PLATFORM "windows+pe")
set(CMAKE_GET_RUNTIME_DEPENDENCIES_TOOL "objdump")

file(GLOB executables "${runtime_root}/bin/*.exe")
file(GLOB libraries "${runtime_root}/bin/*.dll")
file(GLOB_RECURSE modules "${runtime_root}/lib/*.dll")
file(GET_RUNTIME_DEPENDENCIES
  EXECUTABLES ${executables}
  LIBRARIES ${libraries}
  MODULES ${modules}
  DIRECTORIES "${runtime_root}/bin" "${runtime_dir}"
  PRE_EXCLUDE_REGEXES "^(api|ext)-ms-win-"
  RESOLVED_DEPENDENCIES_VAR resolved
  UNRESOLVED_DEPENDENCIES_VAR unresolved
  CONFLICTING_DEPENDENCIES_PREFIX conflicts)

# Some darktable modules have the same basename as the DLL they import.
foreach(name IN LISTS conflicts_FILENAMES)
  set(runtime_dll "")
  foreach(dll IN LISTS "conflicts_${name}")
    get_filename_component(directory "${dll}" DIRECTORY)
    if(directory STREQUAL "${runtime_root}/bin")
      set(runtime_dll "${dll}")
      break()
    elseif(directory STREQUAL runtime_dir)
      set(runtime_dll "${dll}")
    endif()
  endforeach()
  if(NOT runtime_dll)
    message(FATAL_ERROR "Conflicting Windows runtime dependency: ${name} (${conflicts_${name}})")
  endif()
  list(APPEND resolved "${runtime_dll}")
endforeach()

foreach(dll IN LISTS unresolved)
  string(TOLOWER "${dll}" name)
  string(REGEX REPLACE "\\.dll$" "" name "${name}")
  set(import_lib "lib${name}.a")
  execute_process(COMMAND "${runtime_compiler}" "-print-file-name=${import_lib}"
    OUTPUT_VARIABLE import_path OUTPUT_STRIP_TRAILING_WHITESPACE
    RESULT_VARIABLE status)
  if(NOT status EQUAL 0 OR NOT IS_ABSOLUTE "${import_path}" OR NOT EXISTS "${import_path}")
    message(FATAL_ERROR "Missing Windows runtime dependency: ${dll}")
  endif()
endforeach()

foreach(dll IN LISTS resolved)
  file(RELATIVE_PATH relative "${runtime_root}" "${dll}")
  if(relative MATCHES "^\\.\\./")
    get_filename_component(runtime_dll "${dll}" REALPATH)
    file(INSTALL "${runtime_dll}" DESTINATION "${CMAKE_INSTALL_PREFIX}/bin" TYPE SHARED_LIBRARY)
  endif()
endforeach()
