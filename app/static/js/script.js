
document.addEventListener("DOMContentLoaded", function () {

    // =========================================
    // ELEMENT SIDEBAR
    // =========================================

    const sidebar = document.getElementById("sidebar");

    const sidebarToggle = document.getElementById("sidebarToggle");

    const sidebarBackdrop = document.getElementById("sidebarBackdrop");

    const sidebarIcon = sidebarToggle
        ? sidebarToggle.querySelector("i")
        : null;


    // =========================================
    // ELEMENT BOTTOM NAVIGATION
    // =========================================

    const moreToggle = document.getElementById("mobileMoreToggle");

    const morePanel = document.getElementById("mobileMorePanel");

    const moreBackdrop = document.getElementById("mobileMoreBackdrop");

    const moreClose = document.getElementById("mobileMoreClose");


    const mobileBreakpoint = 992;


    // =========================================
    // SIDEBAR OPEN
    // =========================================

    function openSidebar() {

        if (!sidebar || !sidebarBackdrop) return;

        if (window.innerWidth >= mobileBreakpoint) return;

        closeMoreMenu();

        sidebar.classList.add("show");

        sidebarBackdrop.classList.add("show");

        document.body.style.overflow = "hidden";

        if (sidebarToggle) {

            sidebarToggle.setAttribute("aria-expanded", "true");

            sidebarToggle.setAttribute("aria-label", "Tutup navigasi");

        }

        if (sidebarIcon) {

            sidebarIcon.classList.remove("bi-list");

            sidebarIcon.classList.add("bi-x-lg");

        }

    }


    // =========================================
    // SIDEBAR CLOSE
    // =========================================

    function closeSidebar() {

        if (!sidebar || !sidebarBackdrop) return;

        sidebar.classList.remove("show");

        sidebarBackdrop.classList.remove("show");

        document.body.style.overflow = "";

        if (sidebarToggle) {

            sidebarToggle.setAttribute("aria-expanded", "false");

            sidebarToggle.setAttribute("aria-label", "Buka navigasi");

        }

        if (sidebarIcon) {

            sidebarIcon.classList.remove("bi-x-lg");

            sidebarIcon.classList.add("bi-list");

        }

    }


    // =========================================
    // SIDEBAR TOGGLE
    // =========================================

    if (sidebarToggle && sidebar && sidebarBackdrop) {

        sidebarToggle.addEventListener("click", function () {

            if (sidebar.classList.contains("show")) {

                closeSidebar();

            } else {

                openSidebar();

            }

        });


        sidebarBackdrop.addEventListener("click", function () {

            closeSidebar();

        });


        sidebar.querySelectorAll(".nav-link-custom").forEach(function (link) {

            link.addEventListener("click", closeSidebar);

        });

    }


    // =========================================
    // MORE MENU OPEN
    // =========================================

    function openMoreMenu() {

        if (!moreToggle || !morePanel || !moreBackdrop) return;

        closeSidebar();

        morePanel.classList.add("show");

        moreBackdrop.classList.add("show");

        morePanel.setAttribute("aria-hidden", "false");

        moreToggle.setAttribute("aria-expanded", "true");

    }


    // =========================================
    // MORE MENU CLOSE
    // =========================================

    function closeMoreMenu() {

        if (!moreToggle || !morePanel || !moreBackdrop) return;

        morePanel.classList.remove("show");

        moreBackdrop.classList.remove("show");

        morePanel.setAttribute("aria-hidden", "true");

        moreToggle.setAttribute("aria-expanded", "false");

    }


    // =========================================
    // MORE MENU TOGGLE
    // =========================================

    if (moreToggle && morePanel && moreBackdrop) {

        moreToggle.addEventListener("click", function () {

            if (morePanel.classList.contains("show")) {

                closeMoreMenu();

            } else {

                openMoreMenu();

            }

        });


        // Tombol tutup

        if (moreClose) {

            moreClose.addEventListener("click", closeMoreMenu);

        }


        // Klik area luar panel

        moreBackdrop.addEventListener("click", closeMoreMenu);


        // Klik menu pilihan

        morePanel.querySelectorAll("a").forEach(function (link) {

            link.addEventListener("click", closeMoreMenu);

        });

    }


    // =========================================
    // ESCAPE KEY
    // =========================================

    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {

            closeSidebar();

            closeMoreMenu();

        }

    });


    // =========================================
    // RESPONSIVE RESIZE
    // =========================================

    window.addEventListener("resize", function () {

        if (window.innerWidth >= mobileBreakpoint) {

            closeSidebar();

            closeMoreMenu();

        }

    });


    // =========================================
    // INITIALIZATION
    // =========================================

    closeSidebar();

    closeMoreMenu();

    console.log("HPP UMKM Mobile Navigation berhasil dimuat.");

});
