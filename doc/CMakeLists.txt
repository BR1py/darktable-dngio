#
# Install Doc files
#
# For the end user, in fact, the files in this directory are of little or no relevance.
# So we've limited the installation files to just the authors and license information.
#
set(DOC_FILES ../AUTHORS ../LICENSE)

if ((NOT WIN32) OR BUILD_MSYS2_INSTALL)
  set(doc_destination "${CMAKE_INSTALL_DOCDIR}")
  add_subdirectory(man)
else()
  # Windows doesn't have a standardized location for apps doc subfolders like Linux does,
  # so we put the doc files in the root of installation folder for better visibility.
  #
  set(doc_destination "${CMAKE_INSTALL_BINDIR}/..")
endif()

install(FILES ${DOC_FILES} DESTINATION "${doc_destination}" COMPONENT DTDocuments)

if(DNG_NATIVE_SOURCE_DIR)
  install(FILES "${DNG_NATIVE_SOURCE_DIR}/README.md" "${DNG_NATIVE_SOURCE_DIR}/LICENSE"
    DESTINATION "${doc_destination}/libdngio" COMPONENT DTDocuments)
endif()
