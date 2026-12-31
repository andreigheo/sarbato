// Diagnostic only. Always keep and inspect the original device screenshot.
const path = require('node:path');
const fs = require('node:fs/promises');
const sharp = require('sharp');

async function readImage(file) {
  return sharp(file).toColourspace('srgb').removeAlpha().raw()
    .toBuffer({ resolveWithObject: true });
}

// M005: find three separate green discs or orange rings in the password area.
function ruleRowCenter(data, width, top, bottom) {
  const icons = [];
  for (let x = 0; x < width; x++) {
    for (let y = top; y < bottom; y++) {
      const i = (y * width + x) * 3;
      const r = data[i], g = data[i + 1], b = data[i + 2];
      if (!((g - r > 25 && g - b > 45) || (r - g > 45 && g - b > 35))) continue;
      let icon = icons.at(-1);
      if (!icon || x > icon.right + 1) {
        icon = { left: x, right: x, top: y, bottom: y };
        icons.push(icon);
      }
      icon.right = x;
      icon.top = Math.min(icon.top, y);
      icon.bottom = Math.max(icon.bottom, y);
    }
  }
  const plausible = size => size >= 20 && size <= 32;
  const row = icons.filter(i => plausible(i.right - i.left + 1) && plausible(i.bottom - i.top + 1));
  if (row.length !== 3) return null;
  const first = Math.min(...row.map(i => i.top));
  const last = Math.max(...row.map(i => i.bottom));
  return plausible(last - first + 1) ? Math.round((first + last + 1) / 2) : null;
}

async function compare(reference, capture, output) {
  const { data: target, info: { width, height } } = await readImage(reference);
  const { data: actual, info } = await readImage(capture);
  if (width !== info.width || height !== info.height) {
    throw Error('Rezoluții diferite. Folosește o captură la scara de referință, fără deformare.');
  }
  await fs.mkdir(output, { recursive: true });
  const raw = { width, height, channels: 3 };
  const diff = Buffer.alloc(target.length);
  const overlay = Buffer.alloc(target.length);
  const result = {};
  const page = path.basename(reference);
  const regions = { full: [0, 0, width, height] };
  if (page === 'M001.png') {
    Object.assign(regions, {
      mark: [110, 388, 390, 668],
      envelope: [159, 409, 339, 548],
      lettering: [130, 555, 370, 646],
      background: [2, 2, 498, 380],
    });
  } else if (page === 'M002.png') {
    Object.assign(regions, {
      brand: [145, 24, 356, 112],
      artwork: [2, 121, 498, 598],
      heading: [12, 598, 488, 716],
      description: [10, 716, 490, 770],
      register: [24, 795, 476, 878],
      signIn: [24, 878, 476, 958],
      invitation: [24, 958, 476, 1025],
    });
  } else if (page === 'M003.png') {
    // Keep labels and icons measurable even when the form values or consent differ.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 100, 484, 170],
      role: [16, 170, 484, 255],
      roleIcon: [40, 192, 98, 235],
      roleText: [98, 192, 408, 235],
      roleChevron: [408, 192, 464, 235],
      firstNameLabel: [16, 255, 250, 291],
      lastNameLabel: [250, 255, 484, 291],
      firstName: [16, 291, 250, 365],
      lastName: [250, 291, 484, 365],
      emailLabel: [16, 365, 484, 400],
      email: [16, 400, 484, 474],
      passwordLabel: [16, 474, 484, 507],
      password: [16, 507, 484, 576],
      passwordToggle: [408, 522, 464, 563],
      passwordHint: [16, 576, 484, 607],
      confirmPasswordLabel: [16, 607, 484, 642],
      confirmPassword: [16, 642, 484, 720],
      confirmPasswordToggle: [408, 656, 464, 695],
      consentCheckbox: [16, 720, 76, 810],
      consentText: [76, 720, 484, 810],
      register: [16, 824, 484, 936],
      signIn: [16, 936, 484, 1010],
    });
  } else if (page === 'M004.png') {
    // The dimmed form is still visible. Measure it separately from the role sheet.
    Object.assign(regions, {
      dimmedForm: [0, 0, 500, 522],
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      formHeading: [16, 100, 484, 184],
      roleSelector: [16, 192, 484, 282],
      firstName: [16, 285, 484, 400],
      lastName: [16, 400, 484, 522],
      sheet: [0, 522, 500, 1055],
      handle: [200, 534, 304, 568],
      heading: [16, 578, 484, 654],
      organizer: [16, 658, 484, 755],
      organizerRadio: [40, 684, 86, 731],
      calendarIcon: [106, 675, 170, 739],
      organizerLabel: [180, 682, 464, 735],
      service: [16, 755, 484, 852],
      serviceRadio: [40, 780, 86, 827],
      serviceIcon: [106, 771, 170, 835],
      serviceRays: [118, 774, 157, 789],
      serviceLabel: [180, 778, 464, 831],
      team: [16, 852, 484, 949],
      teamRadio: [40, 875, 86, 922],
      teamIcon: [106, 866, 170, 930],
      teamLabel: [180, 873, 464, 926],
      footer: [24, 957, 476, 1018],
    });
  } else if (page === 'M005.png') {
    // The validation row replaces the hint and shifts the rest of the form.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 100, 484, 184],
      role: [16, 184, 484, 284],
      roleIcon: [36, 211, 96, 260],
      roleText: [96, 211, 408, 260],
      roleChevron: [408, 211, 464, 260],
      firstNameLabel: [16, 284, 250, 323],
      lastNameLabel: [250, 284, 484, 323],
      firstName: [16, 323, 250, 400],
      lastName: [250, 323, 484, 400],
      emailLabel: [16, 400, 484, 438],
      email: [16, 438, 484, 513],
      passwordLabel: [16, 513, 484, 551],
      password: [16, 551, 484, 621],
      passwordMask: [40, 565, 408, 606],
      passwordToggle: [408, 565, 464, 606],
      passwordRules: [16, 621, 484, 673],
      lengthIcon: [24, 621, 62, 663],
      lengthLabel: [62, 621, 174, 663],
      caseIcon: [180, 621, 215, 663],
      caseLabel: [215, 621, 373, 663],
      digitIcon: [376, 621, 411, 663],
      digitLabel: [411, 621, 484, 663],
      confirmPasswordLabel: [16, 673, 484, 719],
      confirmPassword: [16, 719, 484, 796],
      confirmPasswordToggle: [408, 731, 464, 772],
      consentCheckbox: [16, 796, 76, 885],
      consentText: [76, 796, 484, 885],
      register: [16, 896, 484, 1000],
      registerLabel: [136, 924, 370, 973],
      footer: [16, 1000, 484, 1055],
    });
  } else if (page === 'M006.png') {
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      artwork: [50, 109, 450, 473],
      letter: [138, 109, 400, 238],
      envelope: [74, 208, 404, 445],
      seal: [186, 302, 286, 402],
      shadow: [60, 400, 420, 473],
      heading: [16, 473, 484, 536],
      description: [16, 536, 484, 625],
      descriptionLine1: [16, 536, 484, 578],
      descriptionLine2: [16, 578, 484, 625],
      code: [16, 636, 484, 747],
      confirm: [16, 762, 484, 870],
      confirmLabel: [120, 795, 380, 840],
      resend: [16, 870, 484, 930],
      changeEmail: [16, 930, 484, 990],
    });
    // Six 64 px boxes on a 74 px pitch, including half the gap on each side.
    for (let i = 0; i < 6; i++) {
      const left = 29 + i * 74;
      regions[`codeBox${i + 1}`] = [left, 646, left + 74, 737];
    }
  } else if (page === 'M007.png') {
    // Keep the system keyboard in the full comparison. Its top is y=704 in the concept.
    Object.assign(regions, {
      content: [0, 0, 500, 704],
      back: [12, 16, 84, 92],
      brand: [166, 16, 350, 92],
      heading: [16, 112, 484, 207],
      description: [16, 207, 484, 305],
      descriptionLine1: [16, 207, 484, 255],
      descriptionLine2: [16, 255, 484, 305],
      code: [16, 311, 484, 441],
      confirm: [16, 463, 484, 572],
      confirmLabel: [120, 492, 380, 543],
      resend: [16, 572, 484, 634],
      keyboard: [0, 704, 500, 1055],
    });
    const edges = [27, 102, 176, 251, 326, 400, 475];
    for (let i = 0; i < 6; i++) {
      const center = Math.round((edges[i] + edges[i + 1]) / 2);
      regions[`codeBox${i + 1}`] = [edges[i], 322, edges[i + 1], 430];
      regions[`digit${i + 1}`] = [center - 23, 347, center + 23, 405];
    }
  } else if (page === 'M008.png') {
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      heading: [16, 112, 484, 212],
      success: [12, 220, 488, 328],
      successIcon: [45, 256, 79, 290],
      successText: [92, 248, 470, 298],
      emailLabel: [16, 328, 484, 380],
      email: [16, 380, 484, 465],
      emailValue: [38, 397, 462, 443],
      passwordLabel: [16, 465, 484, 508],
      password: [16, 508, 484, 598],
      passwordToggle: [408, 526, 464, 573],
      rememberCheckbox: [16, 606, 73, 668],
      rememberLabel: [73, 606, 287, 668],
      forgotPassword: [300, 606, 484, 668],
      signIn: [12, 705, 488, 813],
      signInLabel: [138, 735, 366, 785],
      divider: [16, 819, 484, 875],
      dividerLabel: [218, 819, 282, 875],
      emailLink: [12, 875, 488, 984],
      emailLinkIcon: [60, 903, 123, 954],
      emailLinkLabel: [123, 903, 458, 954],
    });
  } else if (page === 'M018.png') {
    // Keep the address and mask measurable even on an empty login form.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 128, 484, 220],
      emailLabel: [16, 235, 484, 280],
      email: [16, 280, 484, 358],
      emailValue: [40, 295, 460, 341],
      passwordLabel: [16, 358, 484, 404],
      password: [16, 404, 484, 482],
      passwordMask: [40, 419, 405, 466],
      passwordToggle: [410, 419, 466, 466],
      rememberCheckbox: [16, 510, 73, 567],
      rememberLabel: [73, 510, 287, 567],
      forgotPassword: [300, 510, 484, 567],
      signIn: [12, 614, 488, 725],
      signInLabel: [132, 646, 368, 695],
      divider: [16, 733, 484, 788],
      dividerLabel: [218, 733, 282, 788],
      emailLink: [12, 796, 488, 907],
      emailLinkIcon: [76, 826, 135, 877],
      emailLinkLabel: [135, 826, 458, 877],
      footer: [16, 941, 484, 1008],
      registerPrompt: [16, 941, 221, 1008],
      register: [221, 941, 484, 1008],
    });
  } else if (page === 'M019.png') {
    if (width !== 500 || height !== 1055) throw Error('M019 necesită imagini de 500 × 1055 px.');
    // Fixed edges for this profile. Compare the same pixels on both sides, including the IME.
    const gboardTop = 670, conceptTop = 709;
    Object.assign(regions, {
      content: [0, 0, width, gboardTop],
      referenceContent: [0, 0, width, conceptTop],
      androidIme: [0, gboardTop, width, height],
      imeTransition: [0, gboardTop, width, conceptTop],
      keyboard: [0, conceptTop, width, height],
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      heading: [16, 112, 484, 201],
      emailLabel: [16, 215, 484, 260],
      email: [16, 260, 484, 335],
      emailValue: [40, 275, 460, 318],
      passwordLabel: [16, 335, 484, 381],
      password: [16, 381, 484, 462],
      passwordMask: [40, 399, 221, 443],
      passwordCursor: [221, 399, 235, 443],
      passwordToggle: [410, 399, 466, 443],
      rememberCheckbox: [16, 490, 75, 550],
      rememberLabel: [75, 490, 287, 550],
      forgotPassword: [300, 490, 484, 550],
      signIn: [12, 579, 488, gboardTop],
      signInLabel: [132, 606, 372, 654],
    });
  } else if (page === 'M029.png') {
    if (width !== 500 || height !== 1055) throw Error('M029 necesită imagini de 500 × 1055 px.');
    // Both text blocks wrap in the concept. Keep the lines and the space above the CTA measurable.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      heading: [16, 130, 484, 286],
      headingLine1: [16, 130, 484, 209],
      headingLine2: [16, 209, 484, 286],
      description: [16, 286, 484, 384],
      descriptionLine1: [16, 286, 484, 338],
      descriptionLine2: [16, 338, 484, 384],
      emailLabel: [16, 426, 484, 474],
      email: [16, 474, 484, 560],
      emailValue: [46, 493, 455, 539],
      formGap: [16, 560, 484, 752],
      sendLink: [12, 752, 488, 867],
      sendLinkLabel: [134, 781, 370, 835],
      usePassword: [16, 867, 484, 943],
      usePasswordUnderline: [145, 916, 361, 922],
      footer: [0, 943, width, height],
    });
  } else if (page === 'M030.png') {
    if (width !== 500 || height !== 1055) throw Error('M030 necesită imagini de 500 × 1055 px.');
    // The full artwork matches magic_envelope.png, including the shadow to the left.
    Object.assign(regions, {
      back: [8, 12, 80, 89],
      brand: [160, 12, 340, 89],
      artwork: [20, 89, 480, 489],
      plane: [230, 89, 438, 240],
      trail: [126, 192, 280, 334],
      envelope: [96, 254, 348, 453],
      seal: [186, 370, 256, 434],
      shadow: [20, 376, 358, 489],
      heading: [16, 489, 484, 580],
      description: [16, 580, 484, 712],
      descriptionLine1: [16, 580, 484, 631],
      descriptionLine2: [16, 631, 484, 666],
      descriptionLine3: [16, 666, 484, 712],
      actionGap: [16, 712, 484, 752],
      mailAndPaste: [12, 712, 488, 870],
      openEmail: [12, 752, 488, 870],
      openEmailLabel: [114, 779, 388, 832],
      resend: [16, 870, 484, 938],
      resendUnderline: [152, 914, 349, 921],
      changeEmail: [16, 938, 484, 1006],
      changeEmailUnderline: [145, 982, 358, 989],
      footer: [0, 1006, width, height],
    });
  } else if (page === 'M031.png') {
    if (width !== 500 || height !== 1055) throw Error('M031 necesită imagini de 500 × 1055 px.');
    // Match expired_clock.png down to the last row of shadow before the heading.
    Object.assign(regions, {
      back: [8, 12, 80, 89],
      brand: [160, 12, 350, 89],
      artwork: [20, 110, 480, 510],
      clock: [100, 145, 392, 436],
      hands: [178, 200, 332, 322],
      rays: [334, 125, 414, 206],
      shadow: [60, 356, 440, 510],
      heading: [16, 510, 484, 580],
      description: [16, 580, 484, 680],
      descriptionLine1: [16, 580, 484, 631],
      descriptionLine2: [16, 631, 484, 680],
      actionGap: [16, 680, 484, 752],
      sendLink: [12, 752, 488, 870],
      sendLinkLabel: [102, 779, 404, 832],
      usePassword: [16, 870, 484, 942],
      usePasswordUnderline: [95, 914, 409, 922],
      footer: [0, 942, width, height],
    });
  } else if (page === 'M032.png') {
    if (width !== 500 || height !== 1055) throw Error('M032 necesită imagini de 500 × 1055 px.');
    // Keep the full-width shadow and measure both joins between reset_key.png and PAPER.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      heading: [16, 130, 484, 220],
      artwork: [0, 220, width, 540],
      artworkTop: [0, 212, width, 228],
      artworkBottom: [0, 532, width, 548],
      paper: [56, 234, 448, 514],
      key: [222, 282, 325, 460],
      raysLeft: [184, 344, 230, 415],
      raysRight: [324, 331, 371, 400],
      shadow: [0, 394, 448, 540],
      description: [16, 540, 484, 610],
      emailLabel: [16, 610, 484, 662],
      email: [16, 662, 484, 752],
      emailValue: [46, 683, 458, 728],
      formGap: [16, 752, 484, 802],
      reset: [12, 802, 488, 918],
      resetLabel: [70, 830, 438, 880],
      backToLogin: [16, 918, 484, 992],
      backToLoginUnderline: [134, 965, 371, 972],
      footer: [0, 992, width, height],
    });
  } else if (page === 'M033.png') {
    if (width !== 500 || height !== 1055) throw Error('M033 necesită imagini de 500 × 1055 px.');
    // reset_envelope.png stops before the heading. Include the sheet edges in the join checks.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      artwork: [4, 120, 496, 480],
      artworkTop: [0, 112, width, 128],
      artworkBottom: [0, 474, width, 486],
      artworkLeft: [0, 120, 12, 480],
      artworkRight: [488, 120, width, 480],
      envelope: [48, 158, 448, 424],
      branchLeft: [80, 188, 206, 294],
      branchRight: [290, 188, 418, 294],
      seal: [182, 266, 314, 400],
      shadow: [4, 414, 496, 480],
      heading: [16, 480, 484, 552],
      description: [16, 552, 484, 684],
      descriptionLine1: [16, 552, 484, 600],
      descriptionLine2: [16, 600, 484, 635],
      descriptionLine3: [16, 635, 484, 684],
      validity: [16, 684, 484, 776],
      clock: [38, 701, 100, 763],
      validityLabel: [100, 701, 470, 763],
      actionGap: [16, 776, 484, 802],
      openEmail: [12, 802, 488, 918],
      openEmailLabel: [114, 830, 390, 880],
      resend: [16, 918, 484, 992],
      resendUnderline: [155, 965, 348, 972],
      footer: [0, 992, width, height],
    });
  } else if (page === 'M034.png') {
    if (width !== 500 || height !== 1055) throw Error('M034 necesită imagini de 500 × 1055 px.');
    // Keep both fields independent. The three reset checks are stacked, unlike M005.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 350, 92],
      background: [3, 92, 499, 140],
      heading: [16, 140, 484, 228],
      passwordLabel: [16, 244, 484, 292],
      password: [16, 292, 484, 380],
      passwordMask: [48, 310, 408, 357],
      passwordToggle: [408, 310, 470, 357],
      passwordFill: [272, 315, 404, 354],
      resetRules: [16, 380, 484, 544],
      lengthIcon: [32, 384, 94, 436],
      lengthLabel: [94, 384, 484, 436],
      caseIcon: [32, 436, 94, 488],
      caseLabel: [94, 436, 484, 488],
      digitIcon: [32, 488, 94, 540],
      digitLabel: [94, 488, 484, 540],
      confirmPasswordLabel: [16, 570, 484, 622],
      confirmPassword: [16, 622, 484, 708],
      confirmPasswordMask: [48, 638, 408, 685],
      confirmPasswordToggle: [408, 638, 470, 685],
      confirmPasswordFill: [272, 646, 404, 680],
      description: [16, 728, 484, 796],
      save: [12, 802, 488, 918],
      saveLabel: [92, 830, 416, 886],
      footer: [0, 918, width, height],
    });
  } else if (page === 'M035.png') {
    if (width !== 500 || height !== 1055) throw Error('M035 necesită imagini de 500 × 1055 px.');
    // Two-line success notice, empty password and no divider or registration prompt.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 112, 484, 194],
      success: [12, 194, 488, 310],
      successIcon: [36, 222, 90, 282],
      successText: [90, 222, 470, 286],
      successLine1: [90, 222, 470, 252],
      successLine2: [90, 252, 470, 286],
      emailLabel: [16, 310, 484, 356],
      email: [16, 356, 484, 438],
      emailValue: [40, 374, 460, 418],
      passwordLabel: [16, 438, 484, 478],
      password: [16, 478, 484, 562],
      passwordEmpty: [40, 496, 408, 540],
      passwordToggle: [408, 496, 466, 540],
      rememberCheckbox: [16, 578, 73, 644],
      rememberLabel: [73, 578, 287, 644],
      forgotPassword: [300, 578, 484, 644],
      forgotPasswordUnderline: [322, 622, 480, 628],
      login: [12, 682, 488, 784],
      loginLabel: [132, 708, 368, 760],
      actionGap: [16, 771, 484, 798],
      emailLink: [12, 784, 488, 886],
      emailLinkIcon: [72, 808, 135, 857],
      emailLinkLabel: [135, 808, 458, 857],
      footer: [0, 886, width, height],
    });
  } else if (page === 'M036.png') {
    // Both inline errors are visible. The second icon replaces the confirmation eye.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 100, 484, 176],
      role: [16, 176, 484, 261],
      roleIcon: [40, 198, 98, 241],
      roleText: [98, 198, 408, 241],
      roleChevron: [408, 198, 464, 241],
      firstNameLabel: [16, 261, 250, 297],
      lastNameLabel: [250, 261, 484, 297],
      firstName: [16, 297, 250, 371],
      lastName: [250, 297, 484, 371],
      emailLabel: [16, 371, 484, 408],
      email: [16, 408, 484, 477],
      emailValue: [40, 423, 414, 466],
      emailErrorIcon: [428, 430, 458, 460],
      emailError: [16, 477, 484, 511],
      passwordLabel: [16, 511, 484, 546],
      password: [16, 546, 484, 619],
      passwordMask: [40, 559, 408, 599],
      passwordToggle: [408, 559, 464, 599],
      confirmPasswordLabel: [16, 619, 484, 659],
      confirmPassword: [16, 659, 484, 726],
      confirmPasswordMask: [40, 673, 414, 714],
      confirmPasswordErrorIcon: [428, 679, 458, 709],
      confirmPasswordError: [16, 726, 484, 766],
      consentCheckbox: [16, 766, 76, 860],
      consentText: [76, 766, 484, 860],
      register: [16, 872, 484, 976],
      registerLabel: [136, 899, 370, 947],
      footer: [16, 976, 484, 1055],
    });
  } else if (page === 'M037.png') {
    // The invalid code stays visible below the smaller envelope, above its inline error.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      artwork: [70, 96, 430, 418],
      letter: [142, 102, 386, 211],
      envelope: [96, 185, 390, 390],
      seal: [198, 268, 282, 352],
      shadow: [90, 351, 394, 418],
      heading: [16, 418, 484, 484],
      description: [16, 484, 484, 574],
      descriptionLine1: [16, 484, 484, 527],
      descriptionLine2: [16, 527, 484, 574],
      code: [16, 574, 484, 685],
      codeError: [16, 685, 484, 746],
      codeErrorIcon: [30, 690, 70, 731],
      codeErrorText: [70, 685, 484, 746],
      confirm: [16, 746, 484, 860],
      confirmLabel: [120, 778, 380, 831],
      resend: [16, 860, 484, 924],
      changeEmail: [16, 924, 484, 994],
    });
    const edges = [27, 101, 175, 249, 324, 398, 474];
    for (let i = 0; i < 6; i++) {
      const center = Math.round((edges[i] + edges[i + 1]) / 2);
      regions[`codeBox${i + 1}`] = [edges[i], 584, edges[i + 1], 684];
      regions[`digit${i + 1}`] = [center - 23, 607, center + 23, 661];
    }
  } else if (page === 'M038.png') {
    if (width !== 500 || height !== 1055) throw Error('M038 necesită imagini de 500 × 1055 px.');
    // Rejected login retains the email and masked password. Only recovery appears below them.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 112, 484, 196],
      warning: [12, 206, 488, 312],
      warningIcon: [40, 230, 97, 287],
      warningText: [97, 230, 464, 287],
      emailLabel: [16, 312, 484, 363],
      email: [16, 363, 484, 442],
      emailValue: [40, 379, 460, 423],
      passwordLabel: [16, 442, 484, 489],
      password: [16, 489, 484, 568],
      passwordMask: [40, 504, 408, 548],
      passwordToggle: [408, 504, 466, 548],
      optionsGap: [16, 578, 296, 644],
      forgotPassword: [296, 578, 484, 644],
      forgotPasswordUnderline: [306, 615, 476, 620],
      actionGap: [16, 644, 484, 708],
      login: [12, 708, 488, 812],
      loginLabel: [132, 734, 368, 786],
      separator: [16, 822, 484, 878],
      separatorLabel: [218, 830, 282, 870],
      emailLink: [12, 890, 488, 996],
      emailLinkIcon: [76, 917, 138, 968],
      emailLinkLabel: [138, 917, 460, 968],
      footer: [0, 996, width, height],
    });
  } else if (page === 'M012.png') {
    if (width !== 500 || height !== 1055) throw Error('M012 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      heading: [0, 0, width, 213], estimate: [18, 213, 482, 345], styles: [15, 345, 485, 440],
      garden: [18, 440, 248, 684], modern: [248, 440, 486, 684],
      traditional: [18, 684, 248, 924], minimal: [248, 684, 486, 924],
      next: [12, 924, 485, 1030],
    });
  } else if (page === 'M013.png') {
    if (width !== 500 || height !== 1055) throw Error('M013 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      heading: [0, 0, width, 213], venue: [15, 222, 485, 306], photo: [15, 306, 485, 388],
      music: [15, 388, 485, 469], list: [15, 469, 485, 553], symbols: [32, 222, 152, 553],
      preferences: [15, 553, 485, 629], notifications: [15, 629, 485, 712],
      assistant: [15, 712, 485, 790], priority: [15, 790, 485, 866],
      details: [15, 866, 485, 935], next: [12, 935, 485, 1030],
    });
  } else if (page === 'M014.png') {
    if (width !== 500 || height !== 1055) throw Error('M014 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0,0,width,86], art: [15,86,485,342], title: [16,342,484,451],
      names: [16,451,484,562], location: [16,562,484,673], budget: [16,673,484,783],
      preferences: [16,783,484,874], consent: [10,874,490,935], next: [12,935,485,1027],
    });
  } else if (page === 'M015.png') {
    if (width !== 500 || height !== 1055) throw Error('M015 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      logo: [125,20,375,130], art: [0,130,width,610], heading: [12,610,488,680],
      names: [12,680,488,739], progress: [12,739,488,778], info: [12,778,488,894], actions: [12,894,488,1024],
    });
  } else if (page === 'M022.png') {
    if (width !== 500 || height !== 1055) throw Error('M022 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0,0,width,99], title: [20,99,484,186], metadata: [20,186,484,243],
      saved: [18,243,235,310], heading: [16,320,241,460], progress: [16,460,235,549],
      artwork: [235,260,493,560], resume: [18,550,315,635], quick: [16,635,484,730],
      guests: [16,730,484,800], templates: [16,800,484,900], navigation: [0,910,width,height],
    });
  } else if (page === 'M017.png') {
    if (width !== 500 || height !== 1055) throw Error('M017 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0,0,width,99], title: [20,99,484,186], metadata: [20,186,484,250],
      applied: [18,250,480,338], next: [18,338,480,390], task: [16,390,242,533],
      venue: [16,533,242,623], photo: [242,390,491,635], week: [18,635,484,889],
      navigation: [0,920,width,height],
    });
  } else if (page === 'M016.png') {
    if (width !== 500 || height !== 1055) throw Error('M016 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0,0,width,87], progress: [14,87,486,127], heading: [14,127,486,315],
      tasks: [16,315,484,690], checks: [28,315,100,690], edits: [409,315,481,690],
      add: [16,690,484,840], apply: [16,840,484,935], later: [16,935,484,1028],
    });
  } else if (['M051.png', 'M052.png', 'M054.png', 'M055.png', 'M056.png', 'M057.png', 'M059.png', 'M061.png', 'M087.png', 'M089.png', 'M095.png', 'M096.png', 'M107.png', 'M227.png'].includes(page)) {
    const expected = page === 'M227.png' ? 1056 : 1055;
    if (width !== 500 || height !== expected) throw Error(`${page} necesită 500 × ${expected} px.`);
    // Fixed regions from each drawing. The real event can have other data or more fields.
    const areas = {
      'M051.png': {status: [16, 87, 484, 167], thisWeek: [16, 190, 484, 510], later: [16, 528, 484, 822]},
      'M052.png': {month: [15, 99, 485, 190], week: [15, 195, 485, 324], days: [15, 341, 485, 919]},
      'M054.png': {date: [15, 85, 485, 156], times: [15, 174, 133, 915], program: [134, 174, 485, 915]},
      'M055.png': {search: [20, 92, 480, 176], clear: [416, 93, 480, 169],
        firstGroup: [24, 193, 480, 334], secondGroup: [24, 338, 480, 579], otherGroups: [24, 581, 480, 900]},
      'M056.png': {tabs: [18, 98, 485, 174], today: [18, 185, 485, 258],
        first: [18, 258, 485, 371], otherRows: [18, 371, 485, 614], yesterday: [18, 620, 485, 844]},
      'M057.png': {prompt: [18, 91, 485, 201], response: [18, 204, 485, 297],
        proposal: [18, 303, 485, 656], date: [39, 394, 465, 470], time: [39, 470, 465, 546],
        assignee: [39, 546, 465, 633], confirmation: [18, 661, 485, 828]},
      'M059.png': {mode: [15, 93, 485, 181], family: [15, 204, 485, 340], people: [15, 342, 485, 722], contact: [15, 722, 485, 879]},
      'M061.png': {search: [19, 88, 414, 162], filter: [414, 88, 485, 162],
        category: [20, 172, 484, 252], firstLeft: [20, 255, 250, 598], firstRight: [250, 255, 484, 598],
        secondLeft: [20, 599, 250, 920], secondRight: [250, 599, 484, 920]},
      'M087.png': {amount: [15, 105, 485, 252], details: [15, 280, 485, 603], notes: [15, 605, 485, 811]},
      'M089.png': {paper: [30, 94, 470, 526], identity: [15, 529, 485, 654], amounts: [15, 661, 485, 904]},
      'M095.png': {membersHeader: [18, 97, 482, 183], members: [18, 183, 482, 644],
        first: [21, 194, 480, 301], pending: [18, 650, 482, 888], invite: [15, 920, 486, 1026]},
      'M096.png': {today: [18, 95, 484, 161], track: [22, 161, 111, 630],
        first: [111, 165, 486, 251], preview: [111, 251, 293, 436],
        document: [111, 449, 486, 614], yesterday: [18, 652, 484, 918]},
      'M107.png': {vendor: [15, 92, 485, 310], rating: [15, 340, 485, 505], comment: [15, 516, 485, 866]},
      'M227.png': {recipient: [15, 95, 485, 182], artwork: [0, 186, 500, 582], message: [15, 594, 485, 771], album: [15, 786, 485, 904]},
    };
    Object.assign(regions, {header: [0, 0, width, 87], ...areas[page], actions: [14, 921, 486, 1026]});
  } else if (['M086.png', 'M088.png', 'M090.png'].includes(page)) {
    if (width !== 500 || height !== 1055) throw Error('Ecranul financiar necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0, 0, width, 87], create: [409, 0, width, 87],
      searchOrTabs: [15, 87, 485, 176], summary: [15, 176, 485, 342],
      rows: [15, 342, 485, 914], actions: [15, 914, 485, 1026],
    });
  } else if (['M053.png', 'M060.png', 'M106.png', 'M108.png'].includes(page)) {
    if (width !== 500 || height !== 1055) throw Error('Ecranul de detalii necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0, 0, width, 87], identity: [15, 87, 485, 302],
      rows: [15, 302, 485, 701], lower: [15, 701, 485, 914], actions: [15, 914, 485, 1026],
    });
  } else if (['M049.png', 'M050.png', 'M058.png', 'M073.png', 'M085.png', 'M112.png'].includes(page)) {
    if (width !== 500 || height !== 1055) throw Error('Bara de navigare necesită imagini de 500 × 1055 px.');
    // Regiuni fixe ale conceptului. Starea datelor poate schimba conținutul dintre antet și bară.
    Object.assign(regions, {
      header: [0, 0, width, 90], content: [0, 90, width, 930],
      tabs: [0, 930, width, 1026], icons: [12, 949, 488, 989], labels: [12, 990, 488, 1024],
    });
    if (page !== 'M050.png') Object.assign(regions, {
      brand: [12, 4, 192, 83], bell: [336, 6, 406, 82], initials: [406, 6, 488, 82],
      title: [20, 92, 475, 184],
    });
    if (page === 'M050.png') Object.assign(regions, {
      title: [144, 4, 352, 88], stages: [18, 220, 482, 904],
    });
    if (page === 'M073.png' || page === 'M112.png') Object.assign(regions, {
      metadata: [16, 167, 484, 237], directory: [16, 237, 484, 327],
      selection: [16, 327, 484, 390],
    });
    if (page === 'M073.png') Object.assign(regions, {
      summary: [16, 390, 484, 525], counts: [16, 525, 484, 694],
      organisation: [16, 694, 484, 930],
    });
    if (page === 'M112.png') Object.assign(regions, {
      artwork: [16, 390, 484, 655], prompt: [16, 655, 484, 770], actions: [16, 770, 484, 930],
    });
  } else if (['M202.png', 'M203.png', 'M204.png'].includes(page)) {
    if (width !== 500 || height !== 1057) throw Error('Ecranele echipei necesită imagini de 500 × 1057 px.');
    Object.assign(regions, {header: [0, 0, width, 97], actions: [14, 923, 486, 1027]});
    if (page === 'M202.png') Object.assign(regions, {
      event: [20, 118, 480, 252], email: [20, 262, 480, 404], role: [20, 408, 480, 542],
      selection: [20, 550, 480, 692],
    });
    if (page === 'M203.png') Object.assign(regions, {
      identity: [20, 120, 480, 250], permissions: [20, 250, 480, 728], symbols: [20, 250, 108, 728],
    });
    if (page === 'M204.png') Object.assign(regions, {
      context: [0, 97, 500, 559], question: [20, 582, 480, 732],
      transfer: [20, 740, 480, 835], revoke: [20, 835, 480, 922],
    });
  } else if (['M211.png', 'M212.png', 'M213.png'].includes(page)) {
    if (width !== 500 || height !== 1056) throw Error('Acest cadru necesită imagini de 500 × 1056 px.');
    Object.assign(regions, {
      back: [8, 8, 78, 82],
      heading: [82, 8, 462, 82],
      footer: [8, 932, 492, 1024],
      systemInset: [0, 1026, 500, 1056],
    });
    // Measure the reference regions even for alternate states. The camera
    // unavailable screen is reported separately from the live viewfinder.
    if (page === 'M211.png') Object.assign(regions, {
      finder: [0, 92, 500, 889], flash: [26, 905, 124, 1007], shutter: [179, 885, 321, 1025],
    });
    if (page === 'M212.png') Object.assign(regions, {
      preview: [36, 100, 464, 523], name: [28, 524, 472, 612],
      attributes: [20, 612, 480, 856], symbols: [20, 612, 78, 856],
    });
    if (page === 'M213.png') Object.assign(regions, {
      folders: [21, 95, 479, 403], selection: [424, 95, 479, 403],
      period: [21, 414, 479, 625], format: [21, 647, 479, 818],
    });
  } else if (['M205.png', 'M206.png', 'M228.png'].includes(page)) {
    if (width !== 500 || height !== 1056) throw Error('Acest cadru necesită imagini de 500 × 1056 px.');
    Object.assign(regions, {
      back: [8, 8, 72, 76],
      heading: [76, 8, 424, 76],
      footer: [8, 914, 492, 1024],
    });
    // Measure corresponding areas, including extra form rows. These images can
    // contain different ledger values or a read-only event instead of an action.
    if (page === 'M228.png') Object.assign(regions, {
      photo: [0, 98, 500, 506],
      prompt: [20, 536, 480, 665],
      documents: [20, 680, 480, 796],
      primary: [18, 880, 482, 956],
    });
    else Object.assign(regions, {
      amount: [23, 117, 450, 176],
      firstRows: [20, 218, 480, 401],
      options: [20, 401, 480, 596],
      details: [20, 596, 480, 909],
    });
  } else if (page === 'M042.png') {
    if (width !== 500 || height !== 1055) throw Error('M042 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      back: [8, 4, 98, 124], brand: [125, 4, 375, 124], artwork: [20, 127, 480, 490],
      heading: [12, 496, 488, 609], details: [20, 609, 480, 830], actions: [12, 830, 488, 1024],
    });
  } else if (page === 'M094.png') {
    if (width !== 500 || height !== 1055) throw Error('M094 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      header: [0, 0, width, 105], title: [0, 105, width, 232], search: [0, 232, width, 318],
      organisation: [0, 318, width, 621], personal: [0, 621, width, 930],
      symbols: [24, 360, 92, 911], tabs: [0, 930, width, height],
    });
  } else if (page === 'M011.png') {
    if (width !== 500 || height !== 1055) throw Error('M011 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      heading: [10, 4, 490, 218], country: [10, 218, 490, 334], city: [10, 334, 490, 444],
      venue: [10, 444, 490, 509], artwork: [10, 509, 490, 698], estimate: [10, 698, 490, 852],
      transport: [10, 852, 490, 939], next: [10, 939, 490, 1029],
    });
  } else if (page === 'M010.png') {
    if (width !== 500 || height !== 1055) throw Error('M010 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      heading: [10, 4, 490, 237], first: [10, 237, 490, 353], second: [10, 353, 490, 467],
      title: [10, 467, 490, 582], date: [10, 582, 490, 690], unknown: [10, 690, 490, 750],
      moments: [10, 750, 490, 875], next: [10, 875, 490, 1045],
    });
  } else if (page === 'M009.png') {
    if (width !== 500 || height !== 1055) throw Error('M009 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [142, 5, 358, 88], heading: [14, 108, 486, 204], wedding: [10, 218, 490, 331],
      baptism: [10, 332, 490, 441], anniversary: [10, 442, 490, 551], conference: [10, 552, 490, 661],
      corporate: [10, 662, 490, 771], other: [10, 772, 490, 889], next: [12, 910, 488, 1019],
    });
  } else if (page === 'M040.png') {
    if (width !== 500 || height !== 1055) throw Error('M040 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [142, 8, 358, 90], heading: [14, 111, 486, 189], artwork: [20, 190, 480, 548],
      reason: [22, 549, 478, 590], account: [21, 591, 479, 689], help: [20, 713, 480, 820],
      switchAccount: [12, 835, 488, 925], back: [12, 929, 488, 1002],
    });
  } else if (page === 'M028.png') {
    if (width !== 500 || height !== 1055) throw Error('M028 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [142, 8, 358, 90], artwork: [20, 92, 480, 418], heading: [14, 418, 486, 481],
      invitation: [20, 482, 480, 530], details: [20, 535, 480, 788], account: [21, 789, 479, 841],
      accept: [12, 841, 488, 912], decline: [12, 914, 488, 1019],
    });
  } else if (page === 'M026.png') {
    if (width !== 500 || height !== 1055) throw Error('M026 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [142, 8, 358, 101], heading: [15, 112, 485, 207], sender: [96, 208, 404, 340],
      invitation: [20, 342, 480, 445], details: [20, 451, 480, 764], account: [21, 765, 479, 828],
      accept: [12, 829, 488, 912], decline: [147, 913, 353, 1002],
    });
  } else if (page === 'M021.png') {
    if (width !== 500 || height !== 1055) throw Error('M021 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [140, 10, 360, 105], heading: [15, 110, 486, 215], question: [18, 216, 469, 272],
      eventArt: [12, 277, 187, 462], eventLabels: [187, 277, 440, 462],
      vendorArt: [12, 466, 187, 641], vendorLabels: [187, 466, 440, 641],
      actions: [14, 664, 486, 1024],
    });
  } else if (page === 'M020.png') {
    if (width !== 500 || height !== 1055) throw Error('M020 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [12, 4, 192, 90], initials: [400, 4, 492, 90], heading: [15, 98, 485, 203],
      wedding: [10, 206, 177, 395], weddingInfo: [177, 206, 450, 395],
      birthday: [10, 400, 177, 585], birthdayInfo: [177, 400, 450, 585],
      conference: [10, 590, 177, 778], conferenceInfo: [177, 590, 450, 778],
      footer: [10, 790, 490, 1024],
    });
  } else if (page === 'M062.png') {
    if (width !== 500 || height !== 1055) throw Error('M062 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      heading: [110, 0, 355, 80],
      preview: [408, 0, 494, 80],
      embroidery: [32, 89, 468, 305],
      eyebrow: [60, 305, 440, 346],
      selection: [55, 346, 445, 455],
      names: [84, 366, 417, 434],
      date: [100, 474, 400, 519],
      city: [127, 519, 373, 552],
      border: [35, 552, 465, 649],
      tools: [15, 655, 485, 760],
      caption: [32, 777, 200, 816],
      input: [35, 816, 465, 877],
      alignment: [240, 878, 475, 941],
      done: [15, 941, 485, 1031],
      doneLabel: [185, 962, 315, 1010],
    });
  } else if (page === 'M043.png') {
    if (width !== 500 || height !== 1055) throw Error('M043 necesită imagini de 500 × 1055 px.');
    // Alternate login concept. Compare fixed positions against the canonical route.
    Object.assign(regions, {
      brand: [24, 12, 180, 84],
      artwork: [8, 84, 492, 472],
      flowers: [312, 8, 484, 210],
      heading: [16, 472, 484, 545],
      emailLabel: [16, 545, 484, 596],
      email: [16, 596, 484, 675],
      emailIcon: [38, 610, 91, 655],
      emailValue: [91, 610, 462, 655],
      passwordLabel: [16, 675, 484, 715],
      password: [16, 715, 484, 795],
      passwordIcon: [38, 727, 91, 774],
      passwordMask: [91, 727, 409, 774],
      passwordToggle: [409, 727, 465, 774],
      forgotPassword: [16, 795, 484, 850],
      signIn: [12, 850, 488, 946],
      signInLabel: [130, 875, 338, 928],
      signInArrow: [338, 875, 397, 928],
      register: [12, 946, 488, 1032],
      registerLabel: [65, 965, 435, 1013],
      footer: [0, 1032, width, height],
    });
  } else if (page === 'M041.png') {
    if (width !== 500 || height !== 1055) throw Error('M041 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      brand: [134, 30, 366, 145],
      artwork: [6, 160, 494, 618],
      heading: [12, 618, 488, 710],
      description: [12, 710, 488, 790],
      retry: [10, 800, 490, 960],
      retryLabel: [65, 859, 435, 908],
    });
  } else if (page === 'M039.png') {
    if (width !== 500 || height !== 1055) throw Error('M039 necesită imagini de 500 × 1055 px.');
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      heading: [16, 112, 484, 190],
      artwork: [25, 190, 475, 478],
      lock: [152, 205, 347, 455],
      shadow: [64, 451, 423, 478],
      description: [16, 478, 484, 550],
      descriptionLine1: [16, 478, 484, 509],
      descriptionLine2: [16, 509, 484, 550],
      identity: [16, 560, 484, 670],
      avatar: [20, 565, 121, 665],
      initials: [39, 590, 102, 639],
      name: [122, 566, 478, 615],
      email: [122, 615, 478, 660],
      passwordLabel: [16, 670, 484, 718],
      password: [16, 718, 484, 800],
      passwordMask: [40, 732, 408, 776],
      passwordToggle: [408, 732, 466, 776],
      login: [12, 824, 488, 936],
      loginLabel: [132, 852, 368, 906],
      switchAccount: [16, 936, 484, 1000],
      footer: [0, 1000, width, height],
    });
  } else if (page === 'M046.png') {
    // Alternative registration concept. Keep its single name field distinct from M003.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [166, 16, 350, 92],
      heading: [16, 130, 484, 228],
      nameLabel: [16, 228, 484, 286],
      name: [16, 286, 484, 380],
      nameValue: [46, 306, 455, 354],
      emailLabel: [16, 380, 484, 424],
      email: [16, 424, 484, 518],
      emailValue: [46, 444, 455, 493],
      passwordLabel: [16, 518, 484, 562],
      password: [16, 562, 484, 663],
      passwordMask: [46, 584, 400, 632],
      passwordToggle: [400, 584, 455, 632],
      consentCheckbox: [16, 663, 84, 759],
      consentText: [84, 663, 484, 759],
      register: [16, 776, 484, 902],
      registerLabel: [130, 810, 370, 865],
      signIn: [16, 902, 484, 980],
    });
  } else if (page === 'M047.png') {
    // P16 has no back arrow or code editor. Keep the M006 back area measurable.
    Object.assign(regions, {
      back: [12, 16, 84, 92],
      brand: [160, 16, 340, 92],
      artwork: [26, 142, 474, 584],
      letter: [126, 150, 429, 300],
      ornament: [224, 214, 321, 266],
      envelope: [44, 260, 440, 552],
      seal: [189, 391, 289, 491],
      // One fixed crop includes both M006 and M047 seals without realignment.
      sealDetail: [184, 300, 294, 496],
      shadow: [32, 500, 449, 584],
      heading: [16, 584, 484, 664],
      description: [16, 664, 484, 766],
      descriptionLine1: [16, 664, 484, 713],
      descriptionLine2: [16, 713, 484, 766],
      openEmail: [16, 776, 484, 901],
      openEmailLabel: [108, 809, 392, 866],
      resend: [16, 901, 484, 976],
    });
  }
  for (const [name, [left, top, right, bottom]] of Object.entries(regions)) {
    let sum = 0, max = 0, changed = 0, over8 = 0;
    const pixels = (right - left) * (bottom - top);
    for (let y = top; y < bottom; y++) {
      for (let x = left; x < right; x++) {
        let delta = 0;
        for (let c = 0; c < 3; c++) {
          const i = (width * y + x) * 3 + c;
          const d = Math.abs(target[i] - actual[i]);
          sum += d;
          delta = Math.max(delta, d);
          diff[i] = Math.min(255, d * 8);
          overlay[i] = (target[i] + actual[i] + 1) >> 1;
        }
        max = Math.max(delta, max);
        if (delta > 0) changed++;
        if (delta > 8) over8++;
      }
    }
    result[name] = { bounds: [left, top, right, bottom], pixels, changed, over8, max,
      meanAbsChannelError: +(sum / (3 * pixels)).toFixed(4) };
  }
  const save = (pipeline, file) => pipeline.png().toFile(path.join(output, file));
  await save(sharp(diff, { raw }), 'diff-x8.png');
  await save(sharp(overlay, { raw }), 'overlay.png');
  const pair = await sharp({ create: { width: width * 2, height, channels: 3, background: 'white' } })
    .composite([{ input: target, raw, left: 0, top: 0 },
      { input: actual, raw, left: width, top: 0 }]).png().toBuffer();
  await fs.writeFile(path.join(output, 'comparison.png'), pair);
  if (page === 'M002.png') {
    await save(sharp(pair).extract({ left: 0, top: 598, width: width * 2, height: 427 })
      .resize(width * 4, 854, { kernel: 'nearest' }), 'detail.png');
  } else if (['M003.png', 'M004.png', 'M005.png', 'M006.png', 'M007.png', 'M008.png', 'M018.png', 'M019.png', 'M029.png', 'M030.png', 'M031.png', 'M032.png', 'M033.png', 'M036.png', 'M037.png', 'M046.png', 'M047.png'].includes(page)) {
    await save(sharp(pair).resize(width * 4, height * 2, { kernel: 'nearest' }), 'detail.png');
  }
  if (regions.code) {
    const [, top, , bottom] = regions.code;
    await save(sharp(pair).extract({ left: 0, top, width: width * 2, height: bottom - top })
      .resize(width * 8, (bottom - top) * 4, { kernel: 'nearest' }), 'code-detail.png');
  }
  if (regions.passwordRules) {
    const [, top, , bottom] = regions.passwordRules;
    await save(sharp(pair).extract({ left: 0, top, width: width * 2, height: bottom - top })
      .resize(width * 8, (bottom - top) * 4, { kernel: 'nearest' }), 'rules-detail.png');

    // Only this extra detail follows the row. Preserve all horizontal spacing.
    const centers = [target, actual].map(data =>
      ruleRowCenter(data, width, regions.passwordLabel[1], regions.confirmPassword[1]));
    if (centers.every(y => y !== null)) {
      const stripHeight = bottom - top;
      const rows = [];
      for (let y = 0; y < stripHeight; y++) {
        for (const [side, data] of [target, actual].entries()) {
          const offset = (centers[side] - stripHeight / 2 + y) * width * 3;
          rows.push(data.subarray(offset, offset + width * 3));
        }
      }
      const strip = sharp(Buffer.concat(rows), { raw: { ...raw, width: width * 2, height: stripHeight } });
      await save(strip.resize(width * 8, stripHeight * 4, { kernel: 'nearest' }), 'rules-matched-detail.png');
    }
  }
  async function saveDetail([left, top, right, bottom], scale, file) {
    const w = right - left, h = bottom - top;
    const clips = [];
    for (const x of [left, width + left]) {
      const input = await sharp(pair).extract({ left: x, top, width: w, height: h })
        .resize(w * scale, h * scale, { kernel: 'nearest' }).png().toBuffer();
      clips.push({ input, left: clips.length * w * scale, top: 0 });
    }
    await save(sharp({ create: { width: w * scale * 2, height: h * scale, channels: 3, background: 'white' } })
      .composite(clips), file);
  }
  if (regions.mark) await saveDetail(regions.mark, 2, 'detail.png');
  if (regions.seal) await saveDetail(regions.sealDetail || regions.seal, 4, 'seal-detail.png');
  if (page === 'M018.png') {
    await saveDetail(regions.rememberCheckbox, 4, 'checkbox-detail.png');
    await saveDetail(regions.passwordToggle, 4, 'eye-detail.png');
    await saveDetail(regions.emailLinkIcon, 4, 'email-detail.png');
    await saveDetail(regions.email, 4, 'email-field-detail.png');
  } else if (page === 'M019.png') {
    // Allow room for native scrolling in the paired crops without realigning either image.
    await saveDetail([16, 188, 484, 335], 4, 'email-field-detail.png');
    await saveDetail([16, 312, 484, 462], 4, 'password-detail.png');
    await saveDetail([192, 324, 258, 446], 4, 'cursor-detail.png');
    await saveDetail([410, 324, 466, 446], 4, 'eye-detail.png');
    await saveDetail([16, 420, 75, 550], 4, 'checkbox-detail.png');
    await saveDetail([0, 534, width, 730], 4, 'ime-detail.png');
  } else if (page === 'M029.png') {
    await saveDetail(regions.heading, 4, 'heading-detail.png');
    await saveDetail(regions.description, 4, 'description-detail.png');
    await saveDetail([16, 426, 484, 560], 4, 'email-field-detail.png');
    await saveDetail(regions.sendLink, 4, 'send-link-detail.png');
    await saveDetail([115, 867, 385, 943], 4, 'use-password-detail.png');
  } else if (page === 'M030.png') {
    await saveDetail(regions.plane, 4, 'plane-detail.png');
    await saveDetail(regions.shadow, 4, 'shadow-detail.png');
    await saveDetail(regions.heading, 4, 'heading-detail.png');
    await saveDetail(regions.description, 4, 'description-detail.png');
    await saveDetail(regions.openEmail, 4, 'open-email-detail.png');
    await saveDetail(regions.mailAndPaste, 2, 'mail-paste-detail.png');
    await saveDetail([100, 870, 400, 1006], 4, 'links-detail.png');
  } else if (page === 'M031.png') {
    await saveDetail(regions.clock, 4, 'clock-detail.png');
    await saveDetail(regions.hands, 4, 'hands-detail.png');
    await saveDetail(regions.rays, 4, 'rays-detail.png');
    await saveDetail(regions.shadow, 4, 'shadow-detail.png');
    await saveDetail(regions.heading, 4, 'heading-detail.png');
    await saveDetail(regions.description, 4, 'description-detail.png');
    await saveDetail(regions.sendLink, 4, 'send-link-detail.png');
    await saveDetail(regions.usePassword, 4, 'use-password-detail.png');
  } else if (page === 'M032.png') {
    await saveDetail(regions.heading, 4, 'heading-detail.png');
    await saveDetail([0, 212, width, 548], 4, 'artwork-detail.png');
    await saveDetail([184, 282, 371, 460], 4, 'key-detail.png');
    await saveDetail(regions.shadow, 4, 'shadow-detail.png');
    await saveDetail(regions.description, 4, 'description-detail.png');
    await saveDetail([16, 610, 484, 752], 4, 'email-field-detail.png');
    await saveDetail(regions.reset, 4, 'reset-detail.png');
    await saveDetail(regions.backToLogin, 4, 'back-to-login-detail.png');
  } else if (page === 'M033.png') {
    await saveDetail([0, 112, width, 486], 4, 'artwork-detail.png');
    await saveDetail(regions.shadow, 4, 'shadow-detail.png');
    await saveDetail(regions.heading, 4, 'heading-detail.png');
    await saveDetail(regions.description, 4, 'description-detail.png');
    await saveDetail(regions.clock, 4, 'clock-detail.png');
    await saveDetail(regions.validity, 4, 'validity-detail.png');
    await saveDetail(regions.openEmail, 4, 'open-email-detail.png');
    await saveDetail(regions.resend, 4, 'resend-detail.png');
  } else if (page === 'M034.png') {
    await saveDetail(regions.full, 2, 'detail.png');
    await saveDetail(regions.heading, 3, 'heading-detail.png');
    await saveDetail([16, 244, 484, 380], 4, 'password-detail.png');
    await saveDetail(regions.passwordToggle, 4, 'eye-detail.png');
    await saveDetail(regions.resetRules, 4, 'rules-detail.png');
    await saveDetail([16, 570, 484, 708], 4, 'confirm-password-detail.png');
    await saveDetail(regions.confirmPasswordToggle, 4, 'confirm-eye-detail.png');
    await saveDetail(regions.description, 3, 'description-detail.png');
    await saveDetail([0, 92, width, 140], 4, 'background-detail.png');
    await saveDetail(regions.save, 4, 'save-detail.png');
  } else if (page === 'M035.png') {
    await saveDetail(regions.full, 2, 'detail.png');
    await saveDetail(regions.heading, 3, 'heading-detail.png');
    await saveDetail(regions.success, 4, 'success-detail.png');
    await saveDetail(regions.successIcon, 4, 'success-icon-detail.png');
    await saveDetail([16, 310, 484, 438], 4, 'email-field-detail.png');
    await saveDetail([16, 438, 484, 562], 4, 'password-detail.png');
    await saveDetail(regions.passwordToggle, 4, 'eye-detail.png');
    await saveDetail(regions.rememberCheckbox, 4, 'checkbox-detail.png');
    await saveDetail([16, 578, 484, 644], 4, 'options-detail.png');
    await saveDetail(regions.login, 4, 'login-detail.png');
    await saveDetail(regions.emailLink, 4, 'email-link-detail.png');
    await saveDetail(regions.emailLinkIcon, 4, 'email-detail.png');
  } else if (page === 'M038.png') {
    await saveDetail(regions.full, 2, 'detail.png');
    await saveDetail(regions.heading, 3, 'heading-detail.png');
    await saveDetail(regions.warning, 4, 'warning-detail.png');
    await saveDetail(regions.warningIcon, 4, 'warning-icon-detail.png');
    await saveDetail([16, 312, 484, 442], 4, 'email-field-detail.png');
    await saveDetail([16, 442, 484, 568], 4, 'password-detail.png');
    await saveDetail(regions.passwordToggle, 4, 'eye-detail.png');
    await saveDetail([16, 578, 484, 644], 4, 'options-detail.png');
    await saveDetail(regions.login, 4, 'login-detail.png');
    await saveDetail(regions.separator, 4, 'separator-detail.png');
    await saveDetail(regions.emailLink, 4, 'email-link-detail.png');
    await saveDetail(regions.emailLinkIcon, 4, 'email-detail.png');
  } else if (page === 'M012.png') {
    for (const key of ['heading','estimate','styles','garden','modern','traditional','minimal','next'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M013.png') {
    for (const key of ['heading','venue','photo','music','list','symbols','preferences','notifications',
      'assistant','priority','details','next'])
      await saveDetail(regions[key], key === 'symbols' ? 4 : 2, key + '-detail.png');
  } else if (page === 'M014.png') {
    for (const key of ['header','art','title','names','location','budget','preferences','consent','next'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M015.png') {
    for (const key of ['logo','art','heading','names','progress','info','actions'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M022.png') {
    for (const key of Object.keys(regions).filter(key => key !== 'full'))
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M017.png') {
    for (const key of ['header','title','metadata','applied','next','task','venue','photo','week','navigation'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M016.png') {
    for (const key of ['header','progress','heading','tasks','checks','edits','add','apply','later'])
      await saveDetail(regions[key], ['checks','edits'].includes(key) ? 4 : 2, key + '-detail.png');
  } else if (['M051.png', 'M052.png', 'M054.png', 'M059.png', 'M087.png', 'M089.png', 'M107.png', 'M227.png',
              'M055.png', 'M056.png', 'M057.png', 'M061.png', 'M095.png', 'M096.png', 'M202.png', 'M203.png', 'M204.png', 'M211.png', 'M212.png', 'M213.png',
              'M042.png', 'M049.png', 'M050.png', 'M053.png', 'M058.png', 'M060.png', 'M073.png',
              'M085.png', 'M086.png', 'M088.png', 'M090.png', 'M106.png', 'M108.png', 'M112.png'].includes(page)) {
    for (const key of Object.keys(regions).filter(key => !['full', 'content', 'stages'].includes(key)))
      await saveDetail(regions[key], ['icons', 'labels', 'bell'].includes(key) ? 4 : 2, key + '-detail.png');
  } else if (page === 'M094.png') {
    for (const key of ['header','title','search','organisation','personal','tabs','symbols'])
      await saveDetail(regions[key], key === 'symbols' ? 4 : 2, key + '-detail.png');
  } else if (page === 'M011.png') {
    for (const key of ['heading', 'country', 'city', 'venue', 'artwork', 'estimate', 'transport', 'next'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M010.png') {
    for (const key of ['heading', 'first', 'second', 'title', 'date', 'unknown', 'moments', 'next'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M009.png') {
    for (const key of ['heading', 'wedding', 'baptism', 'anniversary', 'conference', 'corporate', 'other', 'next'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M040.png') {
    for (const key of ['heading', 'artwork', 'reason', 'account', 'help', 'switchAccount', 'back'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M028.png') {
    for (const key of ['heading', 'artwork', 'invitation', 'details', 'account', 'accept', 'decline'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M026.png') {
    for (const key of ['heading', 'sender', 'invitation', 'details', 'account', 'accept', 'decline'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M021.png') {
    for (const key of ['heading', 'eventArt', 'eventLabels', 'vendorArt', 'vendorLabels', 'actions'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M020.png') {
    for (const key of ['heading', 'wedding', 'weddingInfo', 'birthdayInfo', 'conferenceInfo', 'footer'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M062.png') {
    for (const key of ['embroidery', 'selection', 'tools', 'alignment'])
      await saveDetail(regions[key], 2, key + '-detail.png');
  } else if (page === 'M043.png') {
    await saveDetail(regions.full, 2, 'detail.png');
    await saveDetail([8, 8, 492, 472], 2, 'artwork-detail.png');
    for (const key of ['brand', 'heading', 'email', 'password', 'forgotPassword', 'signIn', 'register']) {
      await saveDetail(regions[key], 3, key + '-detail.png');
    }
    await saveDetail(regions.passwordToggle, 4, 'eye-detail.png');
  } else if (page === 'M041.png') {
    await saveDetail(regions.full, 2, 'detail.png');
    for (const key of ['brand', 'artwork', 'heading', 'description', 'retry']) {
      await saveDetail(regions[key], key === 'artwork' ? 2 : 3, key + '-detail.png');
    }
  } else if (page === 'M039.png') {
    await saveDetail(regions.full, 2, 'detail.png');
    await saveDetail(regions.heading, 3, 'heading-detail.png');
    await saveDetail(regions.artwork, 4, 'artwork-detail.png');
    await saveDetail(regions.shadow, 4, 'shadow-detail.png');
    await saveDetail(regions.description, 4, 'description-detail.png');
    await saveDetail(regions.identity, 4, 'identity-detail.png');
    await saveDetail(regions.avatar, 4, 'avatar-detail.png');
    await saveDetail([16, 670, 484, 800], 4, 'password-detail.png');
    await saveDetail(regions.passwordToggle, 4, 'eye-detail.png');
    await saveDetail(regions.login, 4, 'login-detail.png');
    await saveDetail(regions.switchAccount, 4, 'switch-detail.png');
  }
  await fs.writeFile(path.join(output, 'metrics.json'), JSON.stringify(result, null, 2) + '\n');
  console.log(result);
}

if (process.argv.length !== 5) throw Error('node compare.cjs reference.png capture.png output-dir');
compare(...process.argv.slice(2)).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
