// Standalone regression check: link against SDK-enabled LibRaw and pass a
// nonblack lossy Bayer JXL DNG with mandatory OpcodeList2 (e.g. TEST1 export).
#include <libraw/libraw.h>
#include "dng_host.h"

#include <cstdio>

int main(int argc, char **argv)
{
  if(argc != 2) return 2;
  dng_host host;
  LibRaw raw;
  raw.set_dng_host(&host);
  raw.imgdata.rawparams.use_dngsdk = LIBRAW_DNG_ALL;
  raw.imgdata.rawparams.options |= LIBRAW_RAWOPTIONS_DNG_STAGE23_IFPRESENT_JPGJXL
                                  | LIBRAW_RAWOPTIONS_DNG_ALLOWSIZECHANGE
                                  | LIBRAW_RAWOPTIONS_CONVERTFLOAT_TO_INT;
  raw.imgdata.params.half_size = 1;
  int error = raw.open_file(argv[1]);
  if(!error) error = raw.unpack();
  if(error || !(raw.imgdata.process_warnings & LIBRAW_WARN_DNG_STAGE2_APPLIED))
  {
    std::fprintf(stderr, "Expected SDK Stage 2 Bayer input; LibRaw error %d\n", error);
    return 1;
  }
  if(!raw.imgdata.idata.filters || raw.imgdata.idata.colors != 3) return 1;
  error = raw.raw2image();
  if(error) return 1;

  // Half-size packing must retain both green samples for later averaging.
  unsigned long long green1 = 0, green2 = 0;
  const auto &sizes = raw.imgdata.sizes;
  for(unsigned i = 0; i < unsigned(sizes.iwidth) * sizes.iheight; ++i)
  {
    green1 += raw.imgdata.image[i][1];
    green2 += raw.imgdata.image[i][3];
  }
  if(!green1 || !green2)
  {
    std::fprintf(stderr, "Bayer packing lost a green plane: %llu, %llu\n", green1, green2);
    return 1;
  }
  std::puts("SDK Stage 2 preserves both Bayer green planes");
  return 0;
}
